"""Natpakker station collector.

Fetches the newest KNMI 10-minute station observations (dataset 10-minute-in-situ-meteorological-observations 1.0,
CC-BY-4.0) and writes a small obs.json with, per station, what it measures about precipitation right now.
The app uses this to spot drizzle the radar misses (very fine drops from low clouds).

Per station: n = name, la/lo = position, ww = present weather code (WMO 4680, wawa),
dr / pr = seconds of precipitation in the last 10 minutes (rain gauge / present weather sensor),
rg = rain gauge intensity in mm/h. Missing values are left out.
"""
import io, json, os, sys, datetime as dt, urllib.request
import h5py, numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from collect_radar import get  # noqa: E402

API = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/10-minute-in-situ-meteorological-observations/versions/1.0/files"
EPOCH = dt.datetime(1950, 1, 1, tzinfo=dt.timezone.utc)


def main(out):
    key = os.environ["KNMI_API_KEY"]
    listing = json.loads(get(f"{API}?maxKeys=1&orderBy=created&sorting=desc", key))
    name = listing["files"][0]["filename"]
    path = os.path.join(out, "obs.json")
    if os.path.exists(path) and json.load(open(path)).get("source") == name:
        return False
    url = json.loads(get(f"{API}/{name}/url", key))["temporaryDownloadUrl"]
    f = h5py.File(io.BytesIO(get(url)), "r")
    t = EPOCH + dt.timedelta(seconds=float(f["time"][0]))
    val = lambda k, i: None if k not in f or np.isnan(f[k][i].squeeze()) else float(f[k][i].squeeze())
    stations = []
    for i, n in enumerate(f["stationname"][:]):
        la, lo = val("lat", i), val("lon", i)
        if la is None or lo is None:
            continue
        s = {"n": n.decode() if isinstance(n, bytes) else str(n), "la": round(la, 4), "lo": round(lo, 4)}
        for k in ("ww", "dr", "pr", "rg"):
            v = val(k, i)
            if v is not None:
                s[k] = round(v, 2)
        if len(s) > 3:
            stations.append(s)
    os.makedirs(out, exist_ok=True)
    json.dump({"source": name, "t": int(t.timestamp() * 1000), "stations": stations,
               "credit": "KNMI 10-minute station observations, CC-BY-4.0"}, open(path, "w"), separators=(",", ":"))
    print("wrote", name, len(stations), "stations")
    return True


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "radar")
