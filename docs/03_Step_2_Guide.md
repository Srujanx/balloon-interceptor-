# Step 2 Guide — Record Tosses and Build the Dataset

Written 2026-11-21. Step 2 runs **Nov 22–28, 2026**. Step 3 (turret build) runs alongside it, Nov 23–27.

## Context (read this first, helper chat)

This is Step 2 of a balloon interception project for COSC 41001. A depth camera tracks a tossed balloon, and a toy foam launcher hits it. Step 2 records the tosses and builds the labelled dataset. Steps 4–6 then use it to train the balloon detector and the path predictor.

**What already works (Step 1, done Nov 21):**

- Jetson Nano: JetPack 4.6 (L4T R32.7.6), Python 3.6.9, 3.9 GB RAM, 59 GB card with ~26 GB free, MAXN power mode, 7.9 GB swap. No fan.
- RealSense D435i (firmware 5.16.0.1), librealsense 2.55.1 with pyrealsense2. Infrared + depth at 848×480, 90 fps: 89.7 fps, 0 dropped. The projector's dot pattern is visible in the infrared image.
- numpy 1.19.5 needs `OPENBLAS_CORETYPE=ARMV8` (already in `~/.bashrc`).
- Srujan works from a MacBook (under 50 GB free) over SSH. The Jetson is online through a USB Wi-Fi dongle on a phone hotspot.

**Decisions already made:**

- Raw recordings go on a **new USB drive plugged into the Jetson**. The Mac only receives small files (previews, label images, exports).
- Labelling uses **CVAT online (app.cvat.ai)**.
- **Srujan throws alone**, so recording must be hands-free (countdown beeps, fixed recording window).

**Rules for the helper chat:**

- Treat Srujan as a beginner: one step at a time, exact commands, and what the output should look like.
- Don't assume. Ask before acting on unknowns (drive model and size, room layout, OpenCV version).
- All code must run on **Python 3.6.9** with numpy 1.19.5 and the OpenCV that came with JetPack. No dataclasses, no `:=`.
- Don't move on until the current check passes.
- At the end, **write the filled Report back form to this project** as `claude/Step 2 Report.md`.

**Order of work:** 2A drive → 2B room → 2C balloon colour → 2D recorder → 2E record → 2F auto-boxes → 2G split → 2H CVAT → 2I backup.

## Folder layout (use exactly this)

```
/mnt/tossdata/
  intrinsics.json          camera intrinsics + depth scale (saved once)
  sessions.csv             one line per session: id, date, lighting, colour, notes
  splits.json              train / val / test toss IDs (from 2G)
  s01/                     session 1
    t0001/
      ir.npy               uint8,  (N, 480, 848)
      depth.npy            uint16, (N, 480, 848)
      meta.json            toss ID, session, kind (toss/negative), frame numbers,
                           camera + host timestamps, dropped frames, notes
      boxes.json           auto-boxes from 2F
    t0002/ ...
  neg/                     no-balloon clips, same layout
  export/                  label images + pre-annotations for CVAT (2H)
~/balloon/                 all scripts (keep in a git repo)
```

## 2A — Set up the USB drive (Nov 22)

**Goal:** a fast drive on the Jetson for raw recordings.

Size: each toss is about **440 MB** (4 s × 90 fps × 1.2 MB per frame), so 300 tosses need **about 130 GB**. Buy **256 GB minimum**. A **USB SSD** is preferred, because cheap flash drives often write too slowly.

1. Plug the drive into a USB 3 port on the Jetson. The ports will be: camera, Wi-Fi dongle, drive. **Unplug the Coral while recording**.
2. Run `lsblk` and find the new drive (e.g. `sda`). **Check the size matches**, because the next step erases it.
3. Format it as ext4:

```
sudo parted /dev/sda --script mklabel gpt mkpart primary ext4 0% 100%
sudo mkfs.ext4 -L tossdata /dev/sda1
sudo mkdir -p /mnt/tossdata
echo 'LABEL=tossdata /mnt/tossdata ext4 defaults,nofail 0 2' | sudo tee -a /etc/fstab
sudo mount -a
sudo chown $USER:$USER /mnt/tossdata
```

4. Test write speed:

```
dd if=/dev/zero of=/mnt/tossdata/speedtest bs=1M count=2048 oflag=direct status=progress
rm /mnt/tossdata/speedtest
```

**Done when:** after a reboot, `df -h /mnt/tossdata` still shows the drive; write speed written down (≥ 80 MB/s is good).

## 2B — Set up the recording space (Nov 22)

**Goal:** a fixed, repeatable setup, as close as possible to the demo setup.

- [ ] If you can, use the **same room you'll demo in**. Write down which room.
- [ ] Mount the camera on something solid. **Don't move it again** until the evaluation (Step 9). Write down its height and where it points.
- [ ] Tape a **throw spot** on the floor 2.5 m from the camera. Add tape marks at 2 m and 3 m.
- [ ] Close doors and vents (drafts push the balloon).
- [ ] Avoid sunlight and shiny surfaces behind the throw area.
- [ ] Keep the camera's **projector ON** (needed for depth on a plain balloon).
- [ ] Take a phone photo of the setup.

## 2C — Pick the balloon colour (Nov 22)

**Goal:** use the colour that gives the cleanest depth (thin latex can let infrared light through).

Hold or hang the balloon at the **centre of the image, 2.5 m away**, and run `python3 balloon_depth_check.py <colour>`:

```
import sys, time, numpy as np, cv2, pyrealsense2 as rs
colour = sys.argv[1]
p, c = rs.pipeline(), rs.config()
c.enable_stream(rs.stream.infrared, 1, 848, 480, rs.format.y8, 90)
c.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 90)
prof = p.start(c)
scale = prof.get_device().first_depth_sensor().get_depth_scale()
for i in range(5, 0, -1):
    print('\a%d...' % i, flush=True)
    time.sleep(1)
valid, meds = [], []
for _ in range(90):
    f = p.wait_for_frames()
    d = np.asanyarray(f.get_depth_frame().get_data())[225:255, 409:439]
    nz = d[d > 0]
    valid.append(nz.size / d.size)
    if nz.size:
        meds.append(np.median(nz) * scale)
ir = np.asanyarray(f.get_infrared_frame(1).get_data()).copy()
cv2.rectangle(ir, (409, 225), (439, 255), 255, 1)
cv2.imwrite('colour_%s.png' % colour, ir)
p.stop()
print('%s: valid=%.1f%%  depth=%.3f m  jitter=%.1f cm' % (
    colour, 100 * np.mean(valid), np.median(meds), 100 * np.std(meds)))
```

Test 2–3 colours, twice each. Pick the **highest valid %** and **lowest jitter**.

## 2D — Write the recording tools (Nov 22–23)

**Goal:** hands-free recording that never loses frames.

- `save_intrinsics.py` — saves intrinsics + depth scale to `/mnt/tossdata/intrinsics.json` (run once).
- `record.py` — `python3 record.py --session s01 --count 50 --seconds 4 --pause 8 --kind toss`: camera runs continuously; 3-2-1 beep countdown; frames into RAM; then saves `ir.npy`, `depth.npy`, `meta.json` to `/mnt/tossdata/<session>/tNNNN/`; prints toss ID, frames, dropped frames, save time; global toss IDs; Ctrl+C stops after the current toss; `--kind negative` saves to `/mnt/tossdata/neg/`; flushes stale frames before each window.
- `preview.py s01/t0001` — small preview video (IR left, depth right, boxes if present).
- `session_check.py s01` — counts, size, dropped frames, 3 random previews.

**Done when:** `intrinsics.json` exists; a 5-toss test has 0 dropped frames; a preview plays on the Mac; saving a toss takes less time than `--pause`.

## 2E — Record the tosses (Nov 23–25)

**Goal:** at least **300 good tosses** with variety, plus 10 no-balloon clips.

About 6 sessions of ~55 tosses. Vary lighting, toss height, speed, start position, distance, thrower; log each session in `sessions.csv`. Watch `tegrastats` temperatures (no fan). After each session, run `session_check.py`.

## 2F — Auto-boxes with background subtraction (Nov 24–25)

**Goal:** a suggested box around the balloon in every frame, so labelling becomes mostly checking.

`auto_boxes.py` (`python3 auto_boxes.py s01` or `--all`): background subtraction, round candidates (circularity ≥ 0.6) that match the balloon's real size at their depth, nearest to the previous box; saves `boxes.json` (per frame `[x, y, w, h]` or `null`); flags tosses with fewer than 30 boxed frames.
(Final version, v3, uses depth background subtraction instead of IR MOG2 — see the Step 2 report.)

## 2G — Split by toss (Nov 25)

`make_split.py` shuffles toss IDs with **seed 42** → `splits.json`: **70 / 15 / 15** train / val / test. Negative clips split the same way. Never move a toss between splits later.

## 2H — Label in CVAT online (Nov 25–28)

- `select_frames.py`: ~12 frames per toss spread over the boxed frames + 1–2 unboxed frames; ~400 negative frames; images in batches with names like `s01_t0001_f0123`; `batch_NN_coco.json` pre-annotations (COCO 1.0, category `balloon`).
- In CVAT: project `balloon`, one task per batch, upload images, **wait until processing finishes**, upload the COCO pre-annotations, review every frame (F next, D back, N new box, Delete remove), export COCO 1.0.

## 2I — Back up (Nov 28)

Scripts → git; CVAT exports, `splits.json`, `sessions.csv`, `intrinsics.json` → Mac **and** Google Drive. Note that the raw tosses have no second copy.

## Step 2 is done when

| Check | Target |
| --- | --- |
| Good tosses on the drive | ≥ 300 |
| Negative clips | 10 |
| Dropped frames | Total written down (aim for 0) |
| Split | `splits.json`, 70/15/15 by toss, seed 42 |
| Labelled frames | ~4,000 exported from CVAT, ~10% no-balloon |
| Balloon colour | Chosen, with numbers |
| Backup | Small files in two places, scripts in git |

(The dataset was later cut to ~165 tosses / ~2,000 labels for time — see the Step 2 report.)
