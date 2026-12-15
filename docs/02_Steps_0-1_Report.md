```
STEPS 0–1 REPORT — date: 2026-11-21

STEP 0 — PARTS
Jetson power supply (barrel / micro-USB, rating): barrel, 5V 4A (bought figure-8 wall cord at Best Buy)
micro-USB data cable: yes (USB-C to micro-USB)
Jetson Wi-Fi card: no — using TP-Link Archer T3U Plus (AC1300) USB dongle
Pi header pins: no — Vilros hammer-in header, installed Nov 21
Portable screen + cable: no (monitor/TV if needed)
Mac SD slot: yes (via dock)
Parts ordered (list) and latest delivery date: TP-Link Archer T3U Plus, MG996R servo 4-pack, axGear 5.5x2.5 barrel adapter (5A), Vilros hammer header rig, ELEGOO 120pc jumper wires, figure-8 cord, [add rest of order] — delivered: [FILL IN]
Total cost so far (CAD): [FILL IN]

STEP 1A — JETSON ACCESS
SSH to 192.168.55.1 works: yes
L4T version (nv_tegra_release): R32.7.6 (JetPack 4.6)
Python version: 3.6.9
RAM (free -h): 3.9G
microSD size / free space: 59G / 26G free

STEP 1B — INTERNET + PREP
How the Jetson gets online (Wi-Fi / Ethernet / dongle): USB Wi-Fi dongle (TP-Link T3U Plus, rtl88x2bu driver built) on the phone hotspot
ping google.com works: yes
Swap after reboot: 7.9G
Power mode (nvpmodel -q): MAXN

STEP 1C — CAMERA
librealsense version built: 2.55.1 (already installed, not rebuilt)
Camera USB type (rs-enumerate-devices): 3.2
Camera firmware version: 5.16.0.1 (model D435i)
Test result: fps = 89.7   dropped = 0
Dot pattern visible in ir_sample.png: yes

STEP 1D — CORAL
Scarlet Macaw detected: yes (0.758)
Inference time (ms, after the first run): 4.7
Camera test still passes with Coral plugged in: yes (89.7 fps, 0 dropped)

STEP 1E — PI ZERO 2 W
SSH to pizero.local works: yes (also 172.20.10.3)
/dev/serial0 points to: ttyAMA0
/dev/i2c-1 exists: yes

STEP 1F — SERIAL LINK
Replies: 100 /100
Median round trip (ms): 2.09

PROBLEMS / WORKAROUNDS / OPEN QUESTIONS:
- Coral apt repo is gone (404). Installed runtime from GitHub (edgetpu_runtime_20221024, standard frequency) + pycoral 2.0.0 via pip.
- numpy 1.19.5 crashed ("Illegal instruction"). Fixed with OPENBLAS_CORETYPE=ARMV8 in ~/.bashrc.
- Coral examples must run from outside the repo folder (renamed to ~/coral-examples) or Python imports the wrong pycoral.
- Jetson auto-joined a stranger's hotspot via the previous owner's saved profile — deleted it.
- Pi didn't rejoin Wi-Fi after the header install. Logged in over the serial wires and reconnected with nmcli; serial login turned off again afterwards.
- iPhone hotspot needs "Maximize Compatibility" on. pizero.local can be slow — use 172.20.10.3.
- Jetson: nvgetty disabled, user added to dialout.
- Open: Pi runs on a borrowed USB-A charger — need a proper supply before the demo.
- Open: Jetson has no fan ("fan mode not set" warning is harmless) — watch temperature under load.
- Open: previous owner's tailscale and docker are still installed on the Jetson.
```
