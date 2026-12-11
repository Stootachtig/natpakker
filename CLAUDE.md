# Natpakker – working rules for Claude sessions

**One primary chat makes all code changes.** The product owner has decided that a single Claude chat
(the "Natpakker" project chat that built the app) is the only place where code in this repository is changed
and pushed. If you are a different chat or session:
- do not commit or push to this repository;
- you may read the code to answer questions, and describe proposed changes so the owner can pass them on
  to the primary chat.

## Notes for the primary chat
- Always fetch the latest `main` before changing anything.
- `index.html` is the bundled app (Leaflet inlined). Keep `manifest.json`/`apple-touch-icon` links after `<title>`.
- Live at https://natpakker.nl (custom domain via `CNAME`); app-link file lives only at `.well-known/assetlinks.json`.
- `radar` branch is written by the radar relay (`collector/relay.py`, workflow `radar.yml`), which runs day and night and hands over to its next run itself; never edit the branch by hand. A daily 06:00 scheduled check restarts the relay if the radar is stale.
- Android (TWA) project in `android/`. The signing key is never committed. Build with
  `bubblewrap update --skipVersionUpgrade` then `bubblewrap build` — do not pipe `yes` into it
  (that once set the version name to "y").
- Google Play release is on hold until the owner's developer account is verified.
