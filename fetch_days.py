"""Download the sample days from the public AI Village API.

Usage: python fetch_days.py [DATA_DIR] [DATES_FILE]
Writes DATA_DIR/overview.json and one DATA_DIR/ev_YYYY-MM-DD.json per date.
Skips days already downloaded. Pauses between requests, as the API guide
(https://theaidigest.org/village/llms.txt) asks clients not to poll hard.
"""
import os
import sys
import time
import urllib.request

BASE = "https://theaidigest.org/village/api"
VILLAGE = "00ebc425-074c-466f-ab2d-5aa2efa445aa"  # main village
out = sys.argv[1] if len(sys.argv) > 1 else "data"
dates_file = sys.argv[2] if len(sys.argv) > 2 else "dates.txt"


def get(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "village-catch-pilot"})
    with urllib.request.urlopen(req, timeout=180) as r, open(path + ".part", "wb") as f:
        f.write(r.read())
    os.replace(path + ".part", path)


os.makedirs(out, exist_ok=True)
get(BASE + "/overview", os.path.join(out, "overview.json"))
dates = [d.strip() for d in open(dates_file) if d.strip()]
for i, d in enumerate(dates, 1):
    path = os.path.join(out, "ev_%s.json" % d)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        continue
    get("%s/events?villageId=%s&date=%s" % (BASE, VILLAGE, d), path)
    print("%d/%d %s %.1f MB" % (i, len(dates), d, os.path.getsize(path) / 1e6), flush=True)
    time.sleep(3)
