# Siljan Repairshop – Instagram-schemaläggare

Publicerar inlägg till @siljanrepairshop.uf automatiskt på utsatt tid.

## Så funkar det

- `images/` – bilderna till inläggen
- `schedule.json` – listan med inlägg: tid, text och vilka bilder
- `publish.py` – skriptet som publicerar
- `.github/workflows/publish.yml` – kör skriptet var 15:e minut

Varje inlägg i `schedule.json` ser ut så här:

```json
{
  "id": "2026-12-05-lee-jeans",
  "time": "2026-12-05T18:30",
  "caption": "Text till inlägget #jeanslagning",
  "images": ["images/2026-12-05-lee-1.jpg", "images/2026-12-05-lee-2.jpg"],
  "alt_text": ["Beskrivning bild 1", "Beskrivning bild 2"],
  "status": "pending"
}
```

Tiderna är svensk tid. En bild blir ett vanligt inlägg, 2–10 bilder blir en karusell.

`status` blir `published` när inlägget är ute, eller `failed` efter tre misslyckade
försök (felet står då i `error`).

## Hemligheter (Settings → Secrets and variables → Actions)

- `IG_USER_ID` – Instagram-kontots ID
- `IG_TOKEN` – åtkomstnyckel från Meta

Testa nyckeln: Actions → "Publicera Instagram-inlägg" → Run workflow → kryssa i
"Testa bara att nyckeln fungerar".

## Begränsningar

- Instagram tillåter 50 inlägg via API per dygn.
- GitHub kör schemat ungefär var 15:e minut, ibland några minuter sent.
- Bilder ska vara JPEG med format mellan 4:5 (stående) och 1.91:1 (liggande).
