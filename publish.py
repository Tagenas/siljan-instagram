"""Publicerar schemalagda Instagram-inlägg från schedule.json.

Körs av GitHub Actions var 15:e minut. Kräver två hemligheter i repot:
  IG_USER_ID  – Instagram-kontots ID (Instagram Business Account ID)
  IG_TOKEN    – åtkomstnyckel (Page access token) med instagram_content_publish

Användning:
  python publish.py          publicera allt som är på tur
  python publish.py --check  testa att nyckeln fungerar
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://graph.facebook.com/v23.0"
TZ = ZoneInfo("Europe/Stockholm")
SCHEDULE_FILE = "schedule.json"
MAX_ATTEMPTS = 3

IG_USER_ID = os.environ.get("IG_USER_ID", "")
IG_TOKEN = os.environ.get("IG_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "Tagenas/siljan-instagram")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")


def image_url(path: str) -> str:
    if path.startswith("http"):
        return path
    return f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{urllib.parse.quote(path)}"


def api(method: str, endpoint: str, params: dict) -> dict:
    params = {**params, "access_token": IG_TOKEN}
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{endpoint}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = body[:300]
        raise RuntimeError(f"{e.code}: {msg}") from None


def wait_until_ready(container_id: str) -> None:
    for _ in range(30):
        status = api("GET", container_id, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram kunde inte behandla bilden ({status})")
        time.sleep(5)
    raise RuntimeError("Instagram blev inte klar med bilden i tid")


def publish(post: dict) -> str:
    images = post["images"]
    caption = post.get("caption", "")
    alt = post.get("alt_text", [])

    if len(images) == 1:
        params = {"image_url": image_url(images[0]), "caption": caption}
        if alt:
            params["alt_text"] = alt[0]
        container = api("POST", f"{IG_USER_ID}/media", params)["id"]
    else:
        children = []
        for i, img in enumerate(images[:10]):
            params = {"image_url": image_url(img), "is_carousel_item": "true"}
            if i < len(alt) and alt[i]:
                params["alt_text"] = alt[i]
            child = api("POST", f"{IG_USER_ID}/media", params)["id"]
            wait_until_ready(child)
            children.append(child)
        container = api("POST", f"{IG_USER_ID}/media", {
            "media_type": "CAROUSEL",
            "children": ",".join(children),
            "caption": caption,
        })["id"]

    wait_until_ready(container)
    return api("POST", f"{IG_USER_ID}/media_publish", {"creation_id": container})["id"]


def check() -> None:
    info = api("GET", IG_USER_ID, {"fields": "username,name"})
    print(f"Nyckeln fungerar. Kopplat till @{info.get('username')}")
    limit = api("GET", f"{IG_USER_ID}/content_publishing_limit", {"fields": "quota_usage,config"})
    print(f"Publiceringskvot: {json.dumps(limit.get('data', limit))}")


def main() -> None:
    if not IG_USER_ID or not IG_TOKEN:
        msg = "IG_USER_ID och IG_TOKEN saknas. Lägg in dem som hemligheter i GitHub."
        if "--check" in sys.argv:
            sys.exit(msg)
        print(msg)
        return

    if "--check" in sys.argv:
        check()
        return

    with open(SCHEDULE_FILE, encoding="utf-8") as f:
        schedule = json.load(f)

    now = datetime.now(TZ)
    changed = False

    for post in sorted(schedule["posts"], key=lambda p: p["time"]):
        if post.get("status", "pending") != "pending":
            continue
        when = datetime.fromisoformat(post["time"])
        if when.tzinfo is None:
            when = when.replace(tzinfo=TZ)
        if when > now:
            continue

        print(f"Publicerar {post['id']} (planerat {post['time']})")
        try:
            media_id = publish(post)
            post["status"] = "published"
            post["instagram_id"] = media_id
            post["published_at"] = datetime.now(TZ).isoformat(timespec="minutes")
            post.pop("error", None)
            print(f"  Klart: {media_id}")
        except Exception as e:
            post["attempts"] = post.get("attempts", 0) + 1
            post["error"] = str(e)
            if post["attempts"] >= MAX_ATTEMPTS:
                post["status"] = "failed"
            print(f"  Fel (försök {post['attempts']}): {e}")
        changed = True

    if changed:
        with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
            json.dump(schedule, f, ensure_ascii=False, indent=2)
            f.write("\n")
    else:
        print("Inget att publicera just nu.")


if __name__ == "__main__":
    main()
