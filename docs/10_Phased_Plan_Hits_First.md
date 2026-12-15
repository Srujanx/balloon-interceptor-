# Phased Plan — Hits First (Dec 14, 2026)

Written Mon Dec 14, 1:30 pm. **Decision:** get one full chain working first — camera sees the balloon → turret aims → fires → hit. Then improve other areas by priority.

## Progress

- [x] Phase 0 Setup
- [x] Phase 1 See the balloon live (`live_detect.py`)
- [x] Phase 2 Hit a still balloon — pan fit from 4 clicked spots; auto-aim at a new spot pointed correctly
- [x] Phase 3 Hit a moving balloon — first hit
- [ ] Phase 4 Evaluate + video
- [ ] Phase 5 Report, pack, demo

## Main phases

| # | Phase | Done when |
| --- | --- | --- |
| 0 | Setup | Jetson sees the camera; Pi `turret` service `active`; key red |
| 1 | See the balloon live | Box follows the balloon; 3-point distance check |
| 2 | Hit a still balloon | Pan fit; aim/hit at a new spot |
| 3 | Hit a moving balloon | ≥ 1 hit in 10 tosses |
| 4 | Evaluate + video | 20 tosses logged (h/m/j typed); delays + detection rate from the log; video with hits and the safety stops |
| 5 | Report, pack, demo | Report written; packing list; demo at college |

## Backlog (priority order)

| Priority | Item | Why |
| --- | --- | --- |
| A1 | Fresh AAs + firing reliability retest | Jams cap the hit rate |
| A2 | Dart speed + drop (wall test): drop below muzzle height → t = √(2·drop/9.81), speed ≈ distance / t | Dart speed is still a guess |
| A3 | More pan points (6–8) and refit | Fit is from only 4 points |
| A4 | Shorter fire delay — trigger pre-tension | 0.75 s is long |
| A5 | 3-point distance check | Report number |
| A6 | Shorter `fire_pull_ms` (one dart per FIRE) | Cleaner evaluation |
| A7 | Clamp the pan base, balance the blaster | Steadier aim |
| A8 | Coral export, MLP vs physics | Report extras (cut) |

## Cuts if behind

1. A8. 2. Phase 4: 10 tosses instead of 20. 3. Demo fallback: live tracking + predicted path + aiming + FIRE at the computed time, with whatever hits happen — stated honestly in the report.
