# Natpakker
Will I get wet on my bike route? Saves routes, takes your cycling speed, and checks rain along the route for leaving now, +5, +10, +15 and +30 minutes.

## Data
- Rain: KNMI 5-minute radar nowcast (`radar_forecast` 2.0, CC-BY-4.0), published to the `radar` branch by a relay (`collector/relay.py`) that checks KNMI every minute from 05:00 to 23:00 (every 10 minutes at night) and always hands over to its next run; a 30-minute schedule and a daily check restart it if needed. Fallback: KNMI Harmonie / DWD ICON-D2 via Open-Meteo.
- Routes: BRouter (OpenStreetMap). Addresses and base map: PDOK.

## Setup (one time)
1. Repo must be **public** (free unlimited Actions minutes for the 5-minute collector).
2. Settings → Secrets and variables → Actions → new secret `KNMI_API_KEY` = personal KNMI Open Data key.
3. Settings → Pages → Source: **GitHub Actions**.
4. Run "Collect KNMI radar" once by hand, then "Publish app".

Note: GitHub pauses scheduled workflows in repos with no activity for 60 days; a commit or a manual run re-enables it.
