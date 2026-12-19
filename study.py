#!/usr/bin/env python3
"""Astronomical accuracy of mihrab-prayer and adhanpy against JPL DE440 (via Skyfield).

Both libraries run with the same pure astronomical definitions and no adjustments or rounding:
  Fajr  sun centre at -18 deg (morning)      Sunrise / Maghrib  sun centre at -0.8333 deg
  Isha  sun centre at -17 deg (evening)      Dhuhr  meridian transit (hour angle 0)
  Asr   altitude atan(1 / (1 + tan|lat - dec|)), dec at transit (shadow = 1 x object + noon shadow)
The reference is the instant JPL DE440 puts the apparent sun centre (no refraction) at that altitude.

Usage:
  python study.py                                  8 cities, 2000-2049, one day in 5 (the published study)
  python study.py --step 30 --from 2026 --to 2026  a quick run
  python study.py --city "Rabat,34.0209,-6.8416,Africa/Casablanca"   your own place (repeatable)
Writes results.csv and summary.json and prints the summary. The JPL ephemeris de440s.bsp (32 MB) is downloaded
from NASA's servers by Skyfield on the first run.
"""
import argparse
import csv
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
from skyfield.api import Loader, wgs84

import mihrab_prayer as mp
from adhanpy.astronomy.SolarTime import SolarTime
from adhanpy.data.Coordinates import Coordinates
from adhanpy.data.ShadowLength import ShadowLength
from adhanpy.util.DateComponents import DateComponents

ap = argparse.ArgumentParser(description="mihrab-prayer and adhanpy against JPL DE440")
ap.add_argument("--step", type=int, default=5, help="days between compared dates (default 5)")
ap.add_argument("--from", dest="start", type=int, default=2000, help="first year (default 2000)")
ap.add_argument("--to", dest="end", type=int, default=2049, help="last year (default 2049)")
ap.add_argument("--city", action="append", default=[], help='"name,lat,lon,timezone"; replaces the default cities')
ap.add_argument("--processes", type=int, default=8, help="parallel processes (default 8)")
ARGS = ap.parse_args() if __name__ == "__main__" else ap.parse_args([])
STEP = ARGS.step
START, END = date(ARGS.start, 1, 1), date(ARGS.end, 12, 31)
CITIES = [  # name, lat, lon, tz
    ("Jakarta", -6.2088, 106.8456, "Asia/Jakarta"),
    ("Cape Town", -33.9249, 18.4241, "Africa/Johannesburg"),
    ("Makkah", 21.4225, 39.8262, "Asia/Riyadh"),
    ("Cairo", 30.0444, 31.2357, "Africa/Cairo"),
    ("Istanbul", 41.0082, 28.9784, "Europe/Istanbul"),
    ("Kuala Lumpur", 3.1390, 101.6869, "Asia/Kuala_Lumpur"),
    ("Paris", 48.8566, 2.3522, "Europe/Paris"),
    ("Toronto", 43.6532, -79.3832, "America/Toronto"),
]
if ARGS.city:
    CITIES = [(n, float(a), float(b), tz) for n, a, b, tz in (c.split(",") for c in ARGS.city)]
PRAYERS = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"]

load = Loader(".")
eph = load("de440s.bsp")
ts = load.timescale()
sun, earth = eph["sun"], eph["earth"]
engine = mp.PrayerEngine(mp.CalculationConfig(mode="astronomical", fajr_angle=18.0, isha_angle=17.0,
                                              asr_madhhab="shafii", high_latitude="none", rounding="none"))


def jpl_day(lat, lon, d):
    """Reference instants (UTC seconds) for one civil day around local solar noon."""
    obs = earth + wgs84.latlon(lat, lon)
    noon_utc = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc) - timedelta(hours=lon / 15)
    secs = np.arange(-12 * 3600, 12 * 3600 + 1, 60.0)
    t = ts.from_datetimes([noon_utc + timedelta(seconds=float(s)) for s in secs])
    app = obs.at(t).observe(sun).apparent()
    alt, _, _ = app.altaz()
    alt = alt.degrees
    ha, dec, _ = app.hadec()
    ha = (ha.hours + 12) % 24 - 12
    base = noon_utc.timestamp()
    out = {}
    i = np.where((ha[:-1] < 0) & (ha[1:] >= 0))[0]
    if len(i) != 1:
        return None
    i = i[0]
    f = -ha[i] / (ha[i + 1] - ha[i])
    transit = secs[i] + f * 60
    out["dhuhr"] = base + transit
    dec_noon = dec.degrees[i] + f * (dec.degrees[i + 1] - dec.degrees[i])
    asr_alt = math.degrees(math.atan(1 / (1 + math.tan(math.radians(abs(lat - dec_noon))))))

    def cross(target, rising):
        a = alt - target
        idx = np.where((a[:-1] < 0) & (a[1:] >= 0))[0] if rising else np.where((a[:-1] >= 0) & (a[1:] < 0))[0]
        idx = [k for k in idx if (secs[k] < transit) == rising]
        if len(idx) != 1:
            return None
        k = idx[0]
        return base + secs[k] + (-a[k] / (a[k + 1] - a[k])) * 60

    out["fajr"] = cross(-18.0, True)
    out["sunrise"] = cross(-50 / 60, True)
    out["asr"] = cross(asr_alt, False)
    out["maghrib"] = cross(-50 / 60, False)
    out["isha"] = cross(-17.0, False)
    return out


def mihrab_day(lat, lon, tz, d):
    day = engine.day(mp.Location(lat, lon, tz, elevation_m=0.0), d.year, d.month, d.day)
    out = {}
    for p in PRAYERS:
        x = getattr(day, p, None)
        ms = getattr(x, "timestamp_ms", None) if x is not None else None
        out[p] = None if ms is None else ms / 1000
    return out


def adhan_day(lat, lon, d):
    st = SolarTime(DateComponents(d.year, d.month, d.day), Coordinates(lat, lon))
    base = datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()
    hours = {"fajr": st.hour_angle(-18.0, False), "sunrise": st.sunrise, "dhuhr": st.transit,
             "asr": st.afternoon(ShadowLength(1.0)), "maghrib": st.sunset, "isha": st.hour_angle(-17.0, True)}
    return {p: (None if h is None or (isinstance(h, float) and math.isnan(h)) else base + h * 3600)
            for p, h in hours.items()}


def solar_check(lat, lon, t_unix):
    """Altitude error of the engine's sun position at one instant, arc-seconds."""
    sp = json.loads(mp.solar_position(int(t_unix * 1000), lat, lon))
    t = ts.from_datetime(datetime.fromtimestamp(t_unix, timezone.utc))
    app = (earth + wgs84.latlon(lat, lon)).at(t).observe(sun).apparent()
    alt, _, _ = app.altaz()
    _, dec, _ = app.hadec()
    return (sp["altitude_deg"] - alt.degrees) * 3600, (sp["declination_deg"] - dec.degrees) * 3600


def run_city(job):
    (name, lat, lon, tz), start, end, step = job
    rows, solar = [], []
    d = start
    while d <= end:
        ref = jpl_day(lat, lon, d)
        if ref:
            m, a = mihrab_day(lat, lon, tz, d), adhan_day(lat, lon, d)
            for p in PRAYERS:
                r = ref.get(p)
                if r is None:
                    continue
                rows.append([name, d.isoformat(), p, r,
                             None if m.get(p) is None else m[p] - r,
                             None if a.get(p) is None else a[p] - r])
            solar.append(solar_check(lat, lon, ref["dhuhr"] - 3 * 3600))
        d += timedelta(days=step)
    print(name, "done", flush=True)
    return rows, solar


def main():
    from multiprocessing import Pool
    with Pool(max(1, min(ARGS.processes, len(CITIES)))) as pool:
        parts = pool.map(run_city, [(c, START, END, STEP) for c in CITIES])
    rows = [r for p in parts for r in p[0]]
    solar = [x for p in parts for x in p[1]]
    with open("results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["city", "date", "prayer", "jpl_utc", "mihrab_minus_jpl_s", "adhanpy_minus_jpl_s"])
        w.writerows(rows)

    def stats(v):
        v = np.array([x for x in v if x is not None], float)
        return {"n": int(len(v)), "mean": round(float(v.mean()), 2), "mae": round(float(np.abs(v).mean()), 2),
                "rms": round(float(np.sqrt((v ** 2).mean())), 2), "p95": round(float(np.percentile(np.abs(v), 95)), 2),
                "max": round(float(np.abs(v).max()), 2)}


    summary = {"period": f"{START}..{END}", "step_days": STEP, "cities": [c[0] for c in CITIES], "prayers": {}}
    for p in PRAYERS:
        sel = [r for r in rows if r[2] == p]
        summary["prayers"][p] = {"mihrab": stats([r[4] for r in sel]), "adhanpy": stats([r[5] for r in sel])}
    summary["all"] = {"mihrab": stats([r[4] for r in rows]), "adhanpy": stats([r[5] for r in rows])}
    summary["sun_altitude_arcsec"] = stats([s[0] for s in solar])
    summary["sun_declination_arcsec"] = stats([s[1] for s in solar])
    json.dump(summary, open("summary.json", "w", encoding="utf-8"), indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
