# Steps 0–1 Guide — Order Parts and Set Up the Computers

Written 2026-11-08.

## Context (read this first, helper chat)

This guide covers Steps 0–1 of a balloon interception project for COSC 41001. A camera tracks a tossed balloon and a toy foam launcher hits it. Steps 0–1 run **Nov 9–12, 2026**. When they're done, fill in the **Report back** form at the end and paste it into the main project chat.

**Hardware in hand:** Jetson Nano (already assembled), Raspberry Pi Zero 2 W (with microSD card), Coral USB Edge TPU, Intel RealSense D435/D435i.

**How Srujan works:** MacBook, connecting to the Jetson over SSH (no monitor on the Jetson). It's not yet known how the Jetson gets internet.

**Rules for the helper chat:**

- Treat Srujan as a beginner: one step at a time, exact commands, and what the output should look like.
- Don't assume anything. Ask before acting on unknowns (JetPack version, RAM, network, power supply).
- Don't move on until the current check passes. If a check fails, fix it or write it down for the report.

**Order of work:** Step 0 → 1A → 1B → 1C and 1D → 1E → 1F. Step 1E (Pi setup) can run in parallel once the card reader arrives.

## Step 0 — Inspect the kit and order parts (Nov 9)

**Goal:** every missing part is ordered and arrives by **Nov 16**.

### 0.1 Inspect what you already have

- [ ] **Jetson power:** is there a 5 V barrel-jack power supply (round plug), or only micro-USB? Note its rating (e.g. 5 V 4 A).
- [ ] **Jetson cables:** do you have a micro-USB cable that carries data (not charge-only)? You'll need it for Step 1A.
- [ ] **Jetson Wi-Fi:** look under the heatsink for a small card with two thin antenna wires. Note whether it's there.
- [ ] **Pi Zero 2 W:** are there metal header pins soldered along its edge? Is there a micro-USB power supply?
- [ ] **Portable screen:** do you have it, and which cable does it need (HDMI / mini-HDMI)?
- [ ] **Mac:** does it have an SD card slot? If yes, a microSD-to-SD adapter replaces the card reader.

### 0.2 Order

Order the parts from the main plan (launcher, 2 servos, pan-tilt bracket, PCA9685, MOSFET module, key switch + e-stop, 6 V 5 A supply, balloons, backstop net, safety glasses). Add these:

| Item | Why | Order only if |
| --- | --- | --- |
| microSD card reader (USB-C for Mac) | Flash the Pi's card | Mac has no SD slot |
| Female-to-female jumper wires (pack) | Jetson ↔ Pi serial link, servo driver | Always |
| 40-pin header for Pi Zero | Lets wires plug into the Pi | Pi has no header pins |
| 5 V 4 A barrel-jack supply for Jetson | Stable power; frees micro-USB for data | Jetson has no barrel supply |
| USB Wi-Fi dongle (Linux-compatible) | Jetson internet | No Wi-Fi card and no Ethernet near you (see Step 1B) |
| 64 GB microSD (Jetson) | Room to build software | Jetson card is under 32 GB (see Step 1A) |

- [ ] Pick sellers that deliver by Nov 16.
- [ ] Optional: buy a few 30 cm balloons locally so recording can start early.

### Done when

- Every item in 0.1 has an answer written down.
- Every needed part is ordered, with a delivery date on or before Nov 16.
- You know the total cost so far.

## Step 1A — Get into the Jetson from the Mac (Nov 9)

**Goal:** open a terminal on the Jetson from the Mac, and learn what's installed.

The Jetson's micro-USB port acts as a network cable to the Mac. Once plugged in, the Jetson is always at **192.168.55.1**, no Wi-Fi needed.

1. Ask whoever assembled the Jetson for its **username and password**, and whether the first-boot setup was finished.
2. If using a barrel-jack supply: place a jumper on the **J48** pins next to the barrel jack, then plug in the barrel supply.
3. Connect the micro-USB data cable from the Jetson to the Mac. Wait about 1 minute for it to boot.
4. In the Mac Terminal: `ssh <username>@192.168.55.1`
5. **If SSH fails or there's no user yet:** open the serial console instead. Run `ls /dev/cu.usbmodem*`, then `screen /dev/cu.usbmodem<XXXX> 115200` and press Enter. Finish the setup screens there.

Once logged in, run these and write down the results:

| Command | What it tells you | Good result |
| --- | --- | --- |
| `cat /etc/nv_tegra_release` | JetPack/L4T version | Starts with R32 (JetPack 4.x) |
| `python3 --version` | Python version | 3.6.x |
| `free -h` | RAM | About 4 GB (2 GB models need more care) |
| `df -h /` | microSD size and free space | Card ≥ 32 GB, ≥ 10 GB free |

### Done when

- `ssh <username>@192.168.55.1` opens a Jetson terminal from the Mac.
- All four results are written in the Report back form.
- If the card is under 32 GB, a 64 GB card is ordered (Step 0).

## Step 1B — Internet, tools and swap on the Jetson (Nov 9–10)

**Goal:** the Jetson can download software and has enough memory to build it.

### Find out how it can get online

Run `nmcli device`. Then pick the first option that works:

1. **A `wlan0` line appears** → it has Wi-Fi. Connect: `sudo nmcli device wifi connect "<WiFi name>" password "<password>"`. Home Wi-Fi works best; school networks with a login page often don't.
2. **No `wlan0`, but a router is nearby** → plug an Ethernet cable from the Jetson to the router.
3. **Neither** → order a Linux-compatible USB Wi-Fi dongle (Step 0) and use option 1 when it arrives.

Test it: `ping -c 3 google.com` should show 3 replies.

### Install basic tools

```
sudo apt update
sudo apt install -y git cmake python3-pip curl nano
```

Don't run a full `apt upgrade`. It can take hours and may break NVIDIA's packages.

### Add 4 GB of swap (extra memory on the card)

Building the camera software needs more memory than the Jetson has.

```
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Full-power mode (only with the barrel-jack supply)

```
sudo nvpmodel -m 0
sudo jetson_clocks
```

On micro-USB power, skip this; the Jetson may shut down under load.

### Done when

- `ping -c 3 google.com` gets 3 replies.
- `sudo apt update` finishes with no errors.
- `free -h` shows swap of at least 4 GB, also after a reboot.
- `sudo nvpmodel -q` shows MAXN (if on barrel power).

## Step 1C — RealSense camera at 90 fps (Nov 10–11)

**Goal:** Python on the Jetson reads infrared + depth at 848×480, 90 fps.

### Install librealsense (the camera software)

There's no ready-made package for the Jetson's setup, so it's built from source. This takes 1–2 hours. Run it inside `tmux`, so it keeps going if SSH drops (`sudo apt install -y tmux`, then type `tmux`).

```
sudo apt install -y libssl-dev libusb-1.0-0-dev pkg-config python3-dev
git clone https://github.com/IntelRealSense/librealsense.git
cd librealsense
git checkout v2.53.1
sudo ./scripts/setup_udev_rules.sh
mkdir build && cd build
cmake .. -DFORCE_RSUSB_BACKEND=ON -DBUILD_PYTHON_BINDINGS=ON \
  -DPYTHON_EXECUTABLE=$(which python3) -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_GRAPHICAL_EXAMPLES=OFF
make -j2
sudo make install
echo 'export PYTHONPATH=$PYTHONPATH:/usr/local/lib/python3.6/pyrealsense2' >> ~/.bashrc
source ~/.bashrc
```

Notes:

- Keep the camera **unplugged** while running `setup_udev_rules.sh`.
- If the build fails on v2.53.1, try `git checkout v2.50.0` and build again.
- `make -j2` (not more) avoids running out of memory.

### Check the camera

1. Plug the camera into a **blue USB 3 port** on the Jetson, with the cable that came with it.
2. Run `rs-enumerate-devices -s`. It should list the D435 and a USB type of **3.x** (2.x means wrong port or cable).
3. Run `python3 -c "import pyrealsense2"`. No output means it worked.

### 90 fps test

Save this as `test_camera.py` and run `python3 test_camera.py`. It runs for 60 seconds.

```
import time, numpy as np, cv2, pyrealsense2 as rs
p, c = rs.pipeline(), rs.config()
c.enable_stream(rs.stream.infrared, 1, 848, 480, rs.format.y8, 90)
c.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 90)
p.start(c)
n = drops = 0; last = None; t0 = time.time()
while time.time() - t0 < 60:
    f = p.wait_for_frames()
    num = f.get_depth_frame().get_frame_number()
    if last is not None and num != last + 1:
        drops += num - last - 1
    last = num; n += 1
cv2.imwrite('ir_sample.png', np.asanyarray(f.get_infrared_frame(1).get_data()))
print(f'fps={n / (time.time() - t0):.1f} dropped={drops}')
p.stop()
```

Copy `ir_sample.png` to the Mac and look at it: `scp <username>@192.168.55.1:~/ir_sample.png .`

### Done when

- `rs-enumerate-devices -s` shows the D435 on USB 3.x.
- The test prints **fps ≥ 88** and **dropped = 0**. A few drops: write the number down and carry on.
- You've looked at `ir_sample.png` and noted whether a pattern of bright dots is visible (the camera's projector).

## Step 1D — Coral Edge TPU (Nov 11)

**Goal:** the Jetson runs a test model on the Coral.

### Install

```
echo "deb https://packages.cloud.google.com/apt coral-edgetpu-stable main" | sudo tee /etc/apt/sources.list.d/coral-edgetpu.list
curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo apt-key add -
sudo apt update
sudo apt install -y libedgetpu1-std python3-pycoral
```

Then plug the Coral into a USB 3 port. If it was already plugged in, unplug it and plug it back in.

If `apt update` shows a key error for the Coral line, or `python3-pycoral` won't install, stop and ask the helper chat.

### Test with Coral's example

```
git clone https://github.com/google-coral/pycoral.git
cd pycoral
bash examples/install_requirements.sh classify_image.py
python3 examples/classify_image.py \
  --model test_data/mobilenet_v2_1.0_224_inat_bird_quant_edgetpu.tflite \
  --labels test_data/inat_bird_labels.txt \
  --input test_data/parrot.jpg
```

The first run is slow (it loads the model). The next runs show the real speed.

### Done when

- The output names **Ara macao (Scarlet Macaw)**.
- The inference times are written down (ignore the first one).
- The camera test from Step 1C still passes with the Coral plugged in at the same time.

## Step 1E — Raspberry Pi Zero 2 W (Nov 10–12, once you can read the microSD)

**Goal:** SSH into the Pi from the Mac, with I2C and the serial port turned on.

### Flash the card (on the Mac)

Flashing erases the card. Copy anything you need off it first.

1. Install **Raspberry Pi Imager** from raspberrypi.com/software.
2. Insert the Pi's microSD (card reader or SD adapter).
3. Choose: Device **Raspberry Pi Zero 2 W** → OS **Raspberry Pi OS Lite (64-bit)** (under "Raspberry Pi OS (other)") → your card.
4. When it offers to edit settings, set:
    - Hostname: `pizero`
    - Username and password (write them down)
    - Wi-Fi name and password. The Pi Zero 2 W only sees **2.4 GHz** Wi-Fi, and it must be the Mac's network.
    - Services: turn on **SSH** with password login
5. Write the card, then eject it.

### First boot

1. Put the card in the Pi. Power it through the micro-USB port marked **PWR** (the outer one).
2. Wait 2–3 minutes.
3. On the Mac: `ssh <username>@pizero.local`

### Turn on I2C and the serial port

1. Run `sudo raspi-config` → **Interface Options**:
    - **I2C** → Yes
    - **Serial Port** → login shell over serial: **No**; serial hardware: **Yes**
2. Run `sudo nano /boot/firmware/config.txt`, add `dtoverlay=disable-bt` on the last line, and save. This gives the GPIO pins the more reliable serial port.
3. Run `sudo reboot`, wait, and SSH back in.
4. Install: `sudo apt update && sudo apt install -y python3-serial i2c-tools`

### Done when

- `ssh <username>@pizero.local` works from the Mac.
- `ls -l /dev/serial0` points to `ttyAMA0`.
- `ls /dev/i2c-1` exists.
- `python3 -c "import serial"` shows no error.

## Step 1F — Jetson ↔ Pi serial link (Nov 12, needs jumper wires)

**Goal:** the Jetson sends "ping" over 3 wires and the Pi answers "pong". Later this link carries the aiming commands.

### Wire it (both boards OFF)

Both boards use 3.3 V signals, so they connect directly. **Never connect a 5 V pin.**

| Jetson Nano (40-pin header) | → | Raspberry Pi Zero 2 W |
| --- | --- | --- |
| Pin 8 (TX, sends) | → | Pin 10 (RX, receives) |
| Pin 10 (RX, receives) | → | Pin 8 (TX, sends) |
| Pin 6 (GND) | → | Pin 6 (GND) |

Pin 1 on both boards is the pin nearest the small square pad or the "1" marking. Check it before plugging wires in.

### Prepare the Jetson

```
sudo apt install -y python3-serial
sudo usermod -aG dialout $USER
```

Log out and SSH back in so the second command takes effect.

### On the Pi: save as `pong.py` and run `python3 pong.py`

```
import serial
s = serial.Serial('/dev/serial0', 115200, timeout=1)
while True:
    if s.readline().strip() == b'ping':
        s.write(b'pong\n')
```

### On the Jetson: save as `ping.py` and run `python3 ping.py`

```
import serial, time, statistics
s = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.5)
ok, rtts = 0, []
for i in range(100):
    t = time.perf_counter()
    s.write(b'ping\n')
    if s.readline().strip() == b'pong':
        ok += 1
        rtts.append((time.perf_counter() - t) * 1000)
print(f'replies={ok}/100', f'median_ms={statistics.median(rtts):.2f}' if rtts else '')
```

If there are no replies: check TX/RX are crossed, check the grounds are joined, and try `sudo systemctl disable --now nvgetty` on the Jetson.

### Done when

- `ping.py` prints **replies=100/100**.
- The median round-trip time is written down (expect a few milliseconds).
