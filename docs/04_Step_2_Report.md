```
STEP 2 REPORT — date: 2026-12-05 (started Nov 25, finished Dec 5)

2A DRIVE
Drive model / size: Seagate Expansion HDD (portable, USB-powered, USB 3.0 micro-B), 2 TB (1.8T usable)
Write speed (MB/s): 113
Mounts after reboot: yes (ext4, label tossdata, /mnt/tossdata)

2B ROOM
Room (same as demo? yes / no): home hallway, ~3.6 m long — NO (demo room session not recorded yet)
Camera height and direction: 30 cm on the floor (mini tripod). s01: view A, tilted up ~20°. From Dec 4: turned to view B, tilted up ~30°
Throw spot distances taped: 2 m / 2.5 m / 3 m — placed with iPhone Measure (no tape measure), approximate, not camera-verified

2C BALLOON COLOUR
Colour → valid % / depth / jitter (each test): green ~20 cm → 100.0% / 1.499 m / 0.7 cm (width measured by camera: 19.0 cm)
Chosen colour: green (only colour available; balloon is ~20 cm, not the proposal's 30 cm)

2D TOOLS
Scripts written (names): snap.py, check_rec.py, check_box.py, save_intrinsics.py, record.py, preview.py, session_check.py, export_small.py, auto_boxes.py, make_split.py, select_frames.py
5-toss test: dropped frames = 0      save time per toss (s) = 4.7–5.6
OpenCV version: not recorded (JetPack 4.6 default)

2E RECORDING
Sessions (id, lighting, what varied):
  s01 (Nov 25) lights on — view A 20°, medium height, soft, centre, 2.5 m — 55 tosses (t0001–t0055)
  t30 (Dec 4) lights on — view B 30°, tilt test, highest tosses — 3 tosses (t0056–t0058)
  s02 (Dec 4) lights on — view B 30°, mixed height, 2–3 m, left/centre/right — 55 tosses (t0059–t0113)
  s03 (Dec 4) dim (one lamp / hallway light) — view B 30°, mixed height, 2–3 m, left/centre/right — 55 tosses (t0114–t0168)
  neg01 (Dec 4) mixed lighting — 10 no-balloon clips × 5 s (n0169–n0178)
Toss folders recorded: 168 (~74 GB)
Negative clips: 10
Total dropped frames: 0
Max Jetson temperature seen: ~40°C
Extra throwers used: no

2F AUTO-BOXES
Method: v3 depth background subtraction (IR MOG2 versions v1/v2 failed visual checks)
Tosses flagged (< 30 boxed frames): 0
Tosses removed: 0
Tosses kept: 168
Run time: 2054 s for 178 recordings
False boxes on negative clips: 6–96 of 450 frames per clip (~13%), not used

2G SPLIT
Train / val / test tosses: 118 / 25 / 25
Train / val / test negative clips: 7 / 1 / 2
(seed 42, by toss, /mnt/tossdata/splits.json)

2H LABELS
Batches created: 3 (CVAT online, project "balloon"; free plan = 1 project / 3 tasks)
Frames labelled: 2,048 (1,630 boxes)
Frames with no balloon: 418 (200 from negative clips + 218 toss frames)
Average minutes per 100 frames: ~4–5 (batch_01: ~30 min for 700)
Auto-box accuracy: ~95% of frames needed no change (batch_01: ~30–40 fixes / 700)
Export format and where the files are: COCO 1.0 (annotations only) — batch_01/02/03_labels.zip on the Mac Desktop + Google Drive; matching JPEGs in ~/Desktop/cvat_export/batch_NN/

2I BACKUP
Git repo URL: none — scripts backed up as scripts.tgz (6.4 KB)
Backup locations: Mac Desktop + Google Drive: label zips, cvat_export/, scripts.tgz, small_data.tgz (1006 KB: intrinsics.json, sessions.csv, splits.json, all meta.json + boxes.json)
Raw tosses (ir.npy / depth.npy, ~74 GB): only on the USB drive — no second copy

PROBLEMS / WORKAROUNDS / OPEN QUESTIONS:
- Step 2 ran Nov 25 – Dec 5 (planned Nov 22–28), with a 9-day gap. Dataset cut to ~165 tosses / ~2,000 labels (agreed Dec 4) to leave time before the demo.
- Balloon is ~20 cm, not 30 cm: ~34 px wide at 2.5 m (~13 px at 320×320 detector input) → small-object risk in Step 4; smaller dart target.
- Camera can only sit 30 cm high → tilted up instead. 20° was too low (balloon left the top of the frame on high tosses in s01) → turned + tilted to 30°.
- Two camera poses in the data (view A 20°, view B 30°) → gravity direction must be estimated per pose in Steps 5–6.
- "Frame didn't arrive within 5000" when the sleeping USB hard drive spun up right after the camera started → fixed by writing to the drive before starting the camera.
- IR-based auto-boxes missed the balloon against the dark ceiling and boxed the shirt pattern / the balloon's projector shadow → depth-only auto-boxes (v3). v3 still boxes moving people sometimes (negative clips).
- CVAT: annotations uploaded before images finished processing lost a task; batch_03 boxes were imported late. All 3 exports checked: no errors.
- Long pasted commands sometimes split in two → keep commands short.
- Open: demo-room session not recorded; USB power for camera + dongle + HDD; update proposal/PRD balloon size to ~20 cm.
```

Note (Dec 13): the Drive copy of `cvat_export/` turned out to be incomplete; the full set was re-uploaded as `cvat_jpgs.zip`.
