"""Natpakker radar collector.

Fetches the newest KNMI 5-minute radar nowcast (dataset radar_forecast 2.0, CC-BY-4.0),
and turns its 25 frames (+0..+120 min) into small greyscale PNGs the app can read.

Pixel value = rain rate in 0.1 mm/h (0..254), 255 = no data.
Grid: 700 x 765 cells of 1 km, polar stereographic (see meta.json).

Usage: KNMI_API_KEY=... python collect_radar.py OUTPUT_DIR
"""
import io, json, os, sys, time, urllib.request, datetime as dt
import h5py, numpy as np
from PIL import Image

API = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/radar_forecast/versions/2.0/files"


def get(url, key=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Authorization": key} if key else {})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # rate limits / hiccups: back off and retry
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def parse_time(b):  # b'09-DEC-2026;15:10:00.000'
    return dt.datetime.strptime(b.decode()[:17], "%d-%b-%Y;%H:%M").replace(tzinfo=dt.timezone.utc)


def main(out):
    key = os.environ["KNMI_API_KEY"]
    listing = json.loads(get(f"{API}?maxKeys=1&orderBy=created&sorting=desc", key))
    name = listing["files"][0]["filename"]
    os.makedirs(out, exist_ok=True)
    meta_path = os.path.join(out, "meta.json")
    if os.path.exists(meta_path) and json.load(open(meta_path)).get("source") == name:
        print("already up to date:", name)
        return False
    url = json.loads(get(f"{API}/{name}/url", key))["temporaryDownloadUrl"]
    f = h5py.File(io.BytesIO(get(url)), "r")
    g = f["geographic"].attrs
    n = int(f["overview"].attrs["number_image_groups"][0])
    frames = []
    for i in range(1, n + 1):
        img = f[f"image{i}"]
        cal = img["calibration"].attrs
        pv = img["image_data"][:].astype(np.int32)
        bad = (pv == int(cal["calibration_missing_data"][0])) | (pv == int(cal["calibration_out_of_image"][0]))
        mm5 = pv * 0.01  # GEO = 0.01 * PV  -> mm per 5 minutes
        v = np.clip(np.rint(mm5 * 12 * 10), 0, 254).astype(np.uint8)  # 0.1 mm/h steps
        v[bad] = 255
        fn = f"f{i - 1:02d}.png"
        Image.fromarray(v, "L").save(os.path.join(out, fn), optimize=True)
        t = parse_time(img.attrs["image_datetime_valid"])
        frames.append({"t": int(t.timestamp() * 1000), "file": fn})
    meta = {
        "source": name,
        "issued": frames[0]["t"],
        "step_min": 5,
        "value": "rain rate in 0.1 mm/h over the 5 minutes ending at t; 255 = no data",
        "grid": {
            "cols": int(g["geo_number_columns"][0]), "rows": int(g["geo_number_rows"][0]),
            "col_offset": float(g["geo_column_offset"][0]), "row_offset": float(g["geo_row_offset"][0]),
            "proj4": f["geographic/map_projection"].attrs["projection_proj4_params"].decode(),
        },
        "frames": frames,
        "credit": "KNMI radar nowcast, CC-BY-4.0",
    }
    json.dump(meta, open(meta_path, "w"), indent=1)
    print("wrote", name, "->", out)
    return True


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "radar")
