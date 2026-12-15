"""Natpakker radar relay.

Keeps the radar fresh without depending on GitHub's (often late) 5-minute timer:
- checks KNMI every minute (05:00-23:00 Amsterdam time) or every 10 minutes (at night) for ~55 minutes,
  and publishes each new nowcast to the `radar` branch, together with the latest KNMI station
  measurements (obs.json, used to warn about drizzle the radar can't see),
- then always starts the next run itself (workflow_dispatch), day and night, so the chain never depends
  on GitHub's (unreliable) schedule. The 30-minute schedule in the workflow only restarts a broken chain,
  and a daily 06:00 check restarts it as well.

Env: KNMI_API_KEY, GITHUB_REPOSITORY, GH_TOKEN
Optional (testing): RELAY_MINUTES, POLL_SECONDS, PUSH_URL, NO_DISPATCH=1
"""
import datetime as dt, json, os, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(__file__))
from collect_radar import main as collect  # noqa: E402
from collect_obs import main as collect_obs  # noqa: E402

OUT = "out"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GH_TOKEN", "")
BUDGET = float(os.environ.get("RELAY_MINUTES", "55")) * 60
POLL = float(os.environ.get("POLL_SECONDS", "60"))
NIGHT_POLL = float(os.environ.get("NIGHT_POLL_SECONDS", "600"))
PUSH_URL = os.environ.get("PUSH_URL") or f"https://x-access-token:{TOKEN}@github.com/{REPO}"


def active_hours():
    h = dt.datetime.now(ZoneInfo("Europe/Amsterdam")).hour
    return 5 <= h < 23


def fetch_previous_meta():
    os.makedirs(OUT, exist_ok=True)
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPO}/radar/meta.json", timeout=20) as r:
            open(os.path.join(OUT, "meta.json"), "wb").write(r.read())
    except Exception:
        pass


def refresh_obs():
    """Station measurements (for drizzle the radar misses). Never blocks the radar."""
    try:
        collect_obs(OUT)
    except Exception as e:
        print("stations skipped:", e, flush=True)


def publish():
    git = lambda *a: subprocess.run(["git", *a], cwd=OUT, check=True, capture_output=True)
    subprocess.run(["rm", "-rf", os.path.join(OUT, ".git")], check=True)
    git("init", "-q", "-b", "radar")
    git("-c", "user.name=natpakker-bot", "-c", "user.email=natpakker-bot@users.noreply.github.com", "add", "-A")
    git("-c", "user.name=natpakker-bot", "-c", "user.email=natpakker-bot@users.noreply.github.com",
        "commit", "-qm", "radar " + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
    git("push", "-qf", PUSH_URL, "radar")
    print("published", json.load(open(os.path.join(OUT, "meta.json")))["source"], flush=True)


def dispatch_next():
    if os.environ.get("NO_DISPATCH"):
        print("(test) would start the next run")
        return
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/radar.yml/dispatches",
        data=json.dumps({"ref": "main"}).encode(), method="POST",
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"})
    urllib.request.urlopen(req, timeout=20)
    print("started the next run", flush=True)


def run():
    start = time.time()
    fetch_previous_meta()
    while True:
        try:
            if collect(OUT):
                refresh_obs()  # checked only when there is new radar, so KNMI gets few extra requests
                publish()
        except Exception as e:  # KNMI or GitHub hiccup: keep going, try again next minute
            print("attempt failed:", e, flush=True)
        wait = POLL if active_hours() else NIGHT_POLL
        if time.time() - start + wait > BUDGET:
            break
        time.sleep(wait)
    dispatch_next()


if __name__ == "__main__":
    run()
