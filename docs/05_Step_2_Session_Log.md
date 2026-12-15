# Step 2 Session Log — Record Tosses and Build the Dataset (condensed)

Nov 21 – Dec 5, 2026. Full numbers are in `04_Step_2_Report.md`.

## Starting point

- Jetson Nano: JetPack 4.6 (L4T R32.7.6), Python 3.6.9, 3.9 GB RAM, MAXN, 7.9 GB swap, no fan.
- RealSense D435i, firmware 5.16.0.1, librealsense 2.55.1. IR + depth 848×480 @ 90 fps: 89.7 fps, 0 dropped.
- numpy 1.19.5 needs `OPENBLAS_CORETYPE=ARMV8`.
- Work from the Mac over SSH (`jetson@192.168.55.1`, micro-USB cable); Jetson online via a USB Wi-Fi dongle on a phone hotspot.

## Hardware setup (connection order)

Jetson off → check J48 jumper → camera + Wi-Fi dongle into Jetson USB → micro-USB data cable Jetson → Mac → phone hotspot on ("Maximize Compatibility") → barrel power → SSH in → plug in the hard drive last.

## Results by sub-step

| Sub-step | Result |
| --- | --- |
| 2A USB drive | Seagate 2 TB HDD, ext4 `tossdata` at `/mnt/tossdata`, 113 MB/s, mounts after reboot |
| 2B Space | Home hallway; camera 30 cm high on the floor; s01 tilt 20°, then view B tilt 30° |
| 2C Balloon | Green ~20 cm: 100% valid depth, 0.7 cm jitter, 19.0 cm wide by camera |
| 2D Tools | `save_intrinsics.py`, `record.py`, `preview.py`, `session_check.py` + helpers; 0 dropped frames |
| 2E Recording | **168 tosses** + **10 negative clips**, 0 dropped frames, ~74 GB |
| 2F Auto-boxes | v3 depth-based; all 178 recordings in 2054 s; 0 tosses flagged |
| 2G Split | 118 / 25 / 25 tosses; 7 / 1 / 2 negatives (seed 42) |
| 2H CVAT | 2,048 frames reviewed, 1,630 boxes, COCO 1.0 |
| 2I Backup | Mac Desktop + Google Drive (label zips, images, `scripts.tgz`, `small_data.tgz`) |

## Intrinsics

848×480, fx = fy = 427.115, ppx = 424.075, ppy = 234.150, no distortion, depth scale 0.001.

## `record.py`

`python3 record.py --session s01 --count 50 [--seconds 4 --pause 8 --kind toss|negative --colour green --notes "..."]` — beeps 3-2-1-GO, records into RAM (4 s = 360 frames), saves `ir.npy` (uint8 N×480×848), `depth.npy` (uint16), `meta.json` (id, session, kind, colour, notes, date, fps, n_frames, dropped, frame_numbers, camera_ts_ms, host_ts). Global toss IDs; Ctrl+C stops after the current toss; touches the drive (`os.sync()`) before starting the camera.

## Auto-box versions (tested on s02/t0060)

| Version | Method | Result | Problem |
| --- | --- | --- | --- |
| v1 | IR only, MOG2 + round + size filter | 222/360 boxed | Missed the balloon near the dark ceiling; false boxes on shirt/arms |
| v2 | v1 + depth "closer than background" + ring check | 350/360 | False boxes on the wall (projector shadow) |
| v2b | v2 + ≥50% valid depth + 8 cm gap | worse | Wall depth noise |
| **v3 (final)** | **Depth only** | **317/360 boxed, 0 false boxes** | Misses frames with the balloon in the hand |

**v3 method:** depth at 424×240; background = per-pixel median of every 4th frame; "near" = closer than background by more than max(0.25 m, 12% of background distance); 3×3 then 7×7 opening; candidates: circularity ≥ 0.6, aspect 0.6–1.6, median depth ≤ 4 m, real size 0.20 m ±35%, ring check (< 20% of pixels around the box at the same depth ±15 cm); tracking: nearest to the last box. Negative clips: ~13% false boxes (moving people) — accepted.

## Frame selection + CVAT

`select_frames.py`: per toss 10 boxed frames + 1 un-boxed frame; per negative clip 20 frames; JPEG q92 named `<session>_<toss>_f<frame>.jpg`; batches of 700 / 700 / 648 with COCO pre-annotations. CVAT free plan: 1 project, 3 tasks. Always wait for the images to finish processing before uploading annotations.

| Batch | Frames | Pre-boxes | Final boxes | Frames without a box |
| --- | --- | --- | --- | --- |
| 01 | 700 | 636 | 611 | 89 |
| 02 | 700 | 637 | 616 | 84 |
| 03 | 648 | 407 | 403 | 245 (incl. 200 negatives) |
| **Total** | **2,048** | **1,680** | **1,630** | 418 |

## Key decisions

- Portable HDD instead of SSD; plug it in after the Jetson boots.
- Camera 30 cm on the floor, tilted (s01 20°, later 30°) instead of 1 m and level.
- Balloon ~20 cm green (not 30 cm).
- Auto-boxes switched from IR MOG2 to depth background subtraction (v3).
- Dataset cut to ~165 tosses / ~2,000 labels for time.

## Problems / workarounds

- Long pasted commands split in two → keep commands short.
- "Frame didn't arrive within 5000" when the sleeping HDD spun up → `os.sync()` before starting the camera.
- Commands run in the wrong window (Jetson vs Mac) → check the prompt.
- Long jobs on the Jetson run with `nohup ... &`.
- Raw tosses have no second copy.
