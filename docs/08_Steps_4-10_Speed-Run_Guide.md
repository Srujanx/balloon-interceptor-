# Steps 4–10 Speed-Run Guide — From Turret to Demo (condensed)

Written 2026-12-13 (Sun evening). Demo: Tue Dec 15, 2026, at college. About 1.5 days left, so this guide cuts the plan down to what the demo and the report need. (From Dec 14 1:30 pm the work followed `10_Phased_Plan_Hits_First.md`.)

## Decisions for the speed run

| Part | Demo (live) | Report (offline) |
| --- | --- | --- |
| Detector | Depth auto-box (v3 logic) running live | YOLOv8n trained on Colab with the CVAT labels (replaces the proposal's SSD); compared with the depth auto-box |
| Prediction | Drag physics fitted from the recorded tosses | Small MLP vs physics only if time |
| Turret | Tilt locked level; aim with pan only; fire | |
| Place | College (move the setup) | |

**Cut for time (state honestly in the report):** trained network doesn't run live; MOG2 baseline replaced by the depth auto-box; 10-point 3D accuracy test → 3 points; 50-toss evaluation → ~20 tosses; checkerboard calibration → still-balloon aim calibration; demo-room recordings dropped.

**Rules:** beginner-level steps; don't assume; Jetson code runs on Python 3.6.9; glasses on; never aim at people; confirm with the instructor that firing foam darts in the room is OK; every report number must be real.

## Steps

- **T — Turret fixes:** camera and turret on the same board; fix the pan base; balance; **lock tilt level** (zone ±2°); camera back to its angle.
- **4 — Detector (Colab):** 4A build the YOLO dataset (split by toss ID with `splits.json`); 4B train `yolov8n.pt`, 640, 60 epochs; 4C test mAP/precision/recall + depth auto-box baseline at IoU 0.5; 4D Coral export only if time.
- **5 — 3D tracks + Kalman:** depth = median in the middle 60% of the box; pixel → metres; rotate to a gravity-aligned world frame; Kalman filter; 3-point distance check.
- **6 — Prediction:** fit a = g_eff·down − k·|v|·v on train tosses; on test tosses compare constant velocity vs physics at 100/200/300 ms and the fire-delay horizon; MLP only if time.
- **7 — Measure and calibrate:** fire delay, dart speed, dart drop, gravity from the D435i accelerometer, pan calibration pan = c + k·atan2(X − Xt, Z − Zt).
- **8 — Live system:** capture → background → detect → Kalman → predict → solve (earliest reachable meeting point, fire time = T − flight − fire delay) → serial (HB/AIM/FIRE) → display → log.
- **9 — Evaluate:** 20 tosses, hits, frame-to-decision delay, detection rate, demo video.
- **10 — Report, pack, demo.**

## Success table (proposal targets)

| Measure | Proposal target |
| --- | --- |
| Detection recall (YOLOv8n, test) | ≥ 95% |
| Detection mAP@0.5 (YOLOv8n, test) | ≥ 0.90 |
| 3D distance error (3 points) | ≤ 3 cm |
| Prediction error at 300 ms (physics) | ≤ 5 cm |
| Frame-to-decision delay | ≤ 50 ms |
| Interception rate (20 tosses) | ≥ 50% |

## Packing checklist

Jetson + barrel supply, camera + cable, Wi-Fi dongle, Pi + its supply, serial wires, turret board, 6 V adapter, e-stop, key, blaster + spare AAs, darts, balloons (+ pump), glasses, HDMI cable, monitor (if not provided), extension cord, phone (hotspot), Mac + micro-USB data cable.

## At college (arrive early)

1. Board on a stable surface; camera pointed at the throw zone; empty wall behind the zone; throw spot taped.
2. Power-up order: Jetson → camera, dongle → Pi → 6 V → key OFF.
3. Start `live.py` (it takes the background and gravity at start).
4. One still-balloon aim check (`calib_pan.py`, click the balloon, `auto`).
5. Safety briefing, glasses, then demo.
