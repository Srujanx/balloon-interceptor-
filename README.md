# Balloon Interceptor

Real-time 3D tracking and interception of a tossed balloon — COSC 41001 (Advanced Neural Networks: Deep Learning for Spatial Analysis), Durham College, Dec 2026.

A depth camera tracks a tossed balloon, predicts where it will be, and a toy foam blaster on a pan turret fires at it.

```
RealSense D435i ──USB──▶ Jetson Nano ──serial (HB / AIM / FIRE)──▶ Raspberry Pi Zero 2 W ──I2C──▶ PCA9685 ──▶ 4 servos
 (depth + IR 90 fps,      detect → Kalman → drag physics            safety controller: key switch,      pan · tilt · rev · fire
  accelerometer)          → solve aim + fire time                   heartbeat, zone limits, e-stop       (foam blaster)
```

## Results so far

| Measure | Target | Result |
| --- | --- | --- |
| YOLOv8n test mAP@0.5 / recall / precision | ≥ 0.90 / ≥ 95% | **0.948 / 0.946 / 0.896** |
| Depth auto-box (v3) test precision / recall | — | 0.904 / 0.919 |
| Prediction error at 300 ms (drag physics) | ≤ 5 cm | **4.8 cm** (constant velocity: 14.5 cm) |
| Fire delay (FIRE → dart out) | — | ≈ 0.75 s (measured by sound) |
| Frame-to-decision delay | ≤ 50 ms | 73–152 ms |
| Live hits | ≥ 50% | first hits; limited by dart jams (evaluation in progress) |

Details and every number's source: `docs/09_Steps_4-10_Session_Log.md`.

## Repo layout

| Folder | What | Runs on |
| --- | --- | --- |
| `step2_recording/` | Recording tools, depth auto-boxer (v3), split, frame selection for CVAT | Jetson (Python 3.6) |
| `step4_detector/` | `balloon_yolo.ipynb` — YOLOv8n dataset build, training, test evaluation + auto-box baseline | Google Colab (T4) |
| `step5_6_tracking_prediction/` | 3D tracks, gravity per session, Kalman, drag-physics fit, prediction-error evaluation (+ `raw_tracks.npz`, `splits.json`, `intrinsics.json` to reproduce) | Any Python 3 (numpy, scipy, matplotlib) |
| `step7_measurements/` | Fire tests and measurement helpers | Jetson / Pi / Mac |
| `pi_turret/` | Safety controller: v1 (Step 3), v2 (unused experiment), **v3 = current** (`turret_ctrl.py`), systemd unit | Pi Zero 2 W |
| `jetson_live/` | Live system: `bdet.py` (camera, accelerometer, depth detector, browser view + click), `turret_link.py`, `calib_pan.py`, `live.py`, `balloon_model.py`, `physics.json` | Jetson (Python 3.6) |
| `docs/` | Step guides, reports, session logs and the plan (copies of the project notes; some guides shortened) | — |

## Running the live system (Jetson)

```
cd ~/balloon
python3 calib_pan.py        # once per setup: click the balloon in the browser, aim with a/d, r, fit
python3 live.py dry         # aims, never fires
python3 live.py             # Enter = READY, toss; h/m/j after each shot
```

Live view: `http://192.168.55.1:8080` (Jetson over the USB cable). Start each script with the balloon and people out of view for 2 s (background).

`calib.json` / `calib_points.json` are created on the Jetson by `calib_pan.py` and are not in this repo (they depend on the setup).

## Safety

Glasses on. Fire only at an empty wall, never towards people. The Pi refuses to move or fire unless the key switch is on and Jetson heartbeats arrive every 20 ms; the e-stop cuts servo power.

## Not included

Raw recordings (~74 GB `ir.npy` / `depth.npy`), the labelled images and the trained weights (in Google Drive).
