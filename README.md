# prayer-jpl-accuracy

How accurate is the astronomy behind a prayer-time library? This repository measures it against **JPL DE440**, the
NASA Jet Propulsion Laboratory ephemeris, for two libraries:

- [mihrab-prayer](https://github.com/mihrabhub/mihrab-prayer) (USNO solar algorithms), in its pure astronomical mode;
- [adhanpy](https://pypi.org/project/adhanpy/), the Python port of Adhan (Meeus algorithms).

Both run with the same definitions and **no adjustments, precautionary minutes or rounding**. Every time is
compared, in seconds, with the instant JPL DE440 (through [Skyfield](https://rhodesmill.org/skyfield/)) puts the
apparent sun at the same altitude.

Full write-up (Arabic): https://mihrabhub.com/prayer/astronomical-accuracy

## Definitions

| Time | Definition |
|---|---|
| Fajr | sun centre 18° below the horizon, morning |
| Sunrise, Maghrib | sun centre 0.8333° below the horizon (standard refraction and solar radius) |
| Dhuhr | meridian transit (hour angle 0) |
| Asr | shadow = object + noon shadow: altitude atan(1 / (1 + tan\|lat − dec\|)), declination at transit |
| Isha | sun centre 17° below the horizon, evening |

Flat horizon at sea level. Days on which the sun never reaches an angle (high-latitude summers) are left out.

## Published run

8 cities (Jakarta, Kuala Lumpur, Makkah, Cairo, Istanbul, Toronto, Paris, Cape Town), one day in five from
2000 to 2049: **175,157 times**. mihrab-prayer 1.2.2, adhanpy 1.0.5, Skyfield 1.55, `de440s.bsp`.
Full summary: [results/summary-2000-2049-step5.json](results/summary-2000-2049-step5.json).

Absolute difference from JPL, in seconds:

| Time | mihrab mean | mihrab p95 | mihrab max | adhanpy mean | adhanpy p95 | adhanpy max |
|---|---|---|---|---|---|---|
| Fajr (18°) | 0.99 | 2.51 | 113.49 | 1.09 | 2.91 | 61.13 |
| Sunrise | 0.92 | 2.41 | 5.62 | 0.85 | 2.18 | 4.09 |
| Dhuhr (transit) | 0.71 | 1.74 | 3.53 | 0.67 | 1.63 | 2.89 |
| Asr (shadow 1×) | 0.92 | 2.13 | 4.05 | 20.69 | 53.04 | 64.95 |
| Maghrib | 1.06 | 2.45 | 4.56 | 1.01 | 2.21 | 3.88 |
| Isha (17°) | 1.11 | 2.67 | 10.42 | 2.33 | 6.19 | 10.35 |

- **Sun position.** At 29,224 instants, mihrab-prayer's solar altitude differs from JPL by 10.1″ on average (max 60.8″) and its declination by 7.0″ (max 24.8″).
- **Grazing days.** The large Fajr and Isha maxima come from Paris around the June solstice, when the sun only just reaches 18° below the horizon and crosses it almost tangentially. A tiny difference in solar position then becomes many seconds of time for every library. Outside those days mihrab-prayer's maximum is 6.2 s.
- **Asr.** adhanpy uses the declination of the day rather than at transit, which accounts for its larger Asr error.

## Run it yourself

```
git clone https://github.com/mihrabhub/prayer-jpl-accuracy && cd prayer-jpl-accuracy
pip install -r requirements.txt
python study.py --step 30 --from 2026 --to 2026        # quick run, about a minute
python study.py                                          # the published run, 8 cities, 2000-2049, step 5
python study.py --city "Oslo,59.91,10.75,Europe/Oslo" --city "Dakar,14.69,-17.44,Africa/Dakar"
```

The first run downloads `de440s.bsp` (32 MB) from NASA's servers through Skyfield. Output: `results.csv` (every
time, in seconds from JPL) and `summary.json`.

## Limits

- This measures the astronomy for a given definition. It says nothing about which angle is right for Fajr or Isha.
- Flat horizon at sea level with standard refraction. Real elevation and terrain change sunrise and maghrib.
- Official timetables add their own rules (angles, rounding, precautionary minutes). Matching those is a separate
  question, covered by [prayer-calibration](https://github.com/mihrabhub/prayer-calibration) and
  [prayer-benchmarks](https://github.com/mihrabhub/prayer-benchmarks).

## License

MIT. See [LICENSE](LICENSE).
