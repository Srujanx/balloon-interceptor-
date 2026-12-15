# Steps 4–10 Session Log — From Turret to Demo

Started 2026-12-13 (Sun, 6:55 pm Toronto). Demo: Tue Dec 15, 2026, at college. Since Dec 14 1:30 pm the work follows `10_Phased_Plan_Hits_First.md` (full chain → hits first, then backfill).

## Status (Mon Dec 14, evening)

| Item | Status |
| --- | --- |
| T turret fixes | T1 done (camera + turret on one board). **T4: level tilt = 92**, zone tilt 90–94. T2 / T3 skipped |
| 4A–4C detector | **Done** |
| 5 tracks + Kalman | **Done** except the 3-point distance check |
| 6A–6B physics + prediction errors | **Done** |
| 7 | **7A fire delay ≈ 0.75 s** (sound). **7D** accelerometer in every live script. **7E pan fit done** (click-to-locate, 4 points). 7B/7C dart speed/drop **not measured** (18 m/s estimate in use) |
| Plan Phases 0–3 | **Done** — first live run: 1 hit, 3 close out of 9 FIRE decisions; the rest jammed |
| Phase 4 evaluate + video | In progress |
| 4D Coral, 6C MLP | Cut |

## Setup notes

- No net: firing at an empty wall, away from people. Glasses on.
- Setup order: hotspot on → Jetson (camera, dongle, USB to Mac, barrel power) → Pi power → 6 V + e-stop out → key red. Mac Terminal: Tab 1 Jetson, Tab 2 Pi, Tab 3 Mac. Live view in the Mac browser at http://192.168.55.1:8080 (no monitor needed).
- **Pi controller v3** (`pi_turret/turret_ctrl.py`): ARMED doesn't hold the rev; `REV ON` (auto-off 5 s); FIRE spins up 1.5 s first if the rev is cold; rev off after the shot (saves the AA batteries).
- `jetson_live/turret_link.py` runs the Pi link in a separate process so the heartbeat never starves (it did once when the Jetson was busy).
- Jetson OpenCV is 3.x (`findContours` returns 3 values — handled).

## 4 — Detector (Dec 13)

| Split | Images | Boxes | Negative-clip frames |
| --- | --- | --- | --- |
| train | 1438 | 1138 | 140 |
| val | 295 | 246 | 20 |
| test | 315 | 246 | 40 |

| Detector | Test set | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
| --- | --- | --- | --- | --- | --- |
| **YOLOv8n** (640) | 315 test images (incl. 40 negative-clip frames, 246 boxes) | **0.896** | **0.946** | **0.948** | 0.674 |
| **Depth auto-box v3** | 275 test toss frames, IoU 0.5 | **0.904** | **0.919** | — | — |

YOLOv8n: Ultralytics 8.4.237, Colab T4, 60 epochs, 23 min; val P 0.929, R 0.976, mAP@0.5 0.968; 1.9 ms/image on T4. Caveats: auto-box excludes negative-clip frames; its recall is optimistic (frames were picked mostly where it had a box); the rows are not on identical frame sets.

## 5 — 3D tracks + Kalman (Dec 13)

- 168 tosses, 41,599 boxed frames (`extract_tracks.py` on the Jetson → `raw_tracks.npz`).
- Depth = median in the middle 60% of the box (+0.085 m to the balloon centre).
- **The recordings are keep-up taps** (several arcs per clip), split automatically at time gaps and at hand hits.
- **Real camera tilt from free-flight gravity:** s01 22.1°, t30 28.4°, **s02 20.9°, s03 21.2° (notes said 30°)**, roll ~5° → the live system reads the accelerometer instead of trusting the tilt.
- Kalman (`balloon_model.py`): state x y z vx vy vz, physics acceleration as input; q = 0.3, r = 0.03 m (const-velocity version q = 10, r = 0.02).

## 6 — Path prediction (Dec 13)

Fit on train tosses (robust least squares, 16,328 samples): **g_eff = 2.467 m/s², k = 1.089 1/m** (a balloon falls slowly: buoyancy + added air mass).

Prediction error on test tosses (causal filter, ≥ 15 earlier samples, truth = measured position):

| Horizon | 100 ms | 200 ms | 300 ms | 400 ms | 500 ms |
| --- | --- | --- | --- | --- | --- |
| Constant velocity, mean (cm) | 3.6 | 8.0 | 14.5 | 23.3 | 35.4 |
| **Drag physics, mean (cm)** | **2.3** | **3.5** | **4.8** | **6.3** | **7.4** |
| Drag physics, median (cm) | 2.0 | 3.1 | 4.4 | 5.5 | 6.2 |
| Samples (n) | 1871 | 1332 | 925 | 595 | 388 |

## 7 — Measure and calibrate

**7D gravity:** D435i accelerometer read at the start of every live script (current pose: tilt up 23.2°, roll 0.7°).

**7A fire delay — measured by sound (Dec 14):**
- Recording 1 (iPhone beside the muzzle, 5 FIREs, rev on): sharp click, then the dart through the flywheels **67 ms later (±3 ms)**. One misfire (click, no dart). One FIRE gave 2 darts (full-auto; 0.8 s trigger hold).
- Recording 2 (servo only, magazine out): servo start → click at **+673 ms (sd 6 ms, n = 5)**.
- **Fire delay ≈ 5 + 10 + 673 + 67 ms ≈ 0.75 s.**
- Failed methods: iPhone slow-mo (phone moved; darts too fast to see); RealSense dart detection (darts too fast/thin for depth; out of scope).

**7E pan calibration (Dec 14, `calib_pan.py`):**
- A still balloon on a chair wasn't found by the depth detector (support touching it / too little gap behind; a balloon present during the 2 s background becomes background). Switched to **click-to-locate**: click the balloon in the browser → depth at that pixel → 3D.
- 4 points → **pan = 63.6 − 1.22·atan2(x − 0.55, z + 0.40)**, rms 0.82°. Trusted only inside ≈ 1.3–2 m forward. New-spot check: aimed correctly (by eye).
- Muzzle height ≈ +0.18 m above the camera.

**Firing reliability:** varied from 0% to 100% between tests; failures = dart stuck in the magazine; cause not found (possibly tired AAs).

## 8 — Live system (`live.py`, Dec 14)

- Detector (depth, ~35 fps) → Kalman in a gravity-aligned world frame → drag physics → solve → AIM/FIRE.
- Solve: earliest future time where the predicted balloon is at muzzle height (±8 cm, minus dart drop), 0.8–3 m forward, pan 60–120, and FIRE time = T − flight − 0.75 s − frame age − lead is now. Dart speed 18 m/s (estimate).
- READY: Enter → `REV ON` → toss after ~1.5 s spin-up. One shot per READY.
- Dry run: 6/6 tosses got a FIRE decision; pan followed correctly. Frame → decision 101–135 ms.
- Live run 1: 9 FIRE decisions → **1 hit, 3 close**, the rest jammed. Frame → decision 84–144 ms (target ≤ 50 ms).
- Live run 2: 13 FIRE decisions (some duplicates), 4 darts fired, all close, no hits; misses were **late** → fixed by subtracting the frame age (~0.1 s) and adding a `lead=` option.

## Log

- Dec 13 18:55 — Session started. 4A–4C done by 20:05; 5, 6 done 20:31; T4 done 20:36.
- Dec 13 20:45–23:55 — Fire-delay attempts (slow-mo, RealSense) failed; firing diagnosis.
- Dec 14 13:06 — Voice memos: fire delay ≈ 0.75 s.
- Dec 14 13:25 — Decision: hits first. Phased plan written.
- Dec 14 15:09–16:41 — Phase 1 (live detection), controller v3, Phase 2 (click calibration), Phase 3 (`live.py`): first hit.
- Dec 14 19:04 — Live run 2: late misses → timing fix.
