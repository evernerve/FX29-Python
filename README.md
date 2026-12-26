<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/hero-dark.jpg">
  <img src="docs/media/hero-light.jpg" width="100%" alt="FX29-Python. Force, in four wires. A 3D model of the FX29 load cell with its ribbon cable.">
</picture>

[![Python 3](https://img.shields.io/badge/Python-3-7DA2FF.svg)](#try-it-without-hardware)
[![Raspberry Pi over I²C](https://img.shields.io/badge/Raspberry_Pi-I²C-7DA2FF.svg)](#run-on-a-raspberry-pi)
[![Runs without hardware](https://img.shields.io/badge/simulator-built_in-7DA2FF.svg)](#try-it-without-hardware)
[![Original driver tested on hardware](https://img.shields.io/badge/original_driver-tested_on_hardware-7DA2FF.svg)](#limitations)

[**Try it now**](#try-it-without-hardware) · [Demo](#demo) · [Address change](#changing-the-address) · [Limitations](#limitations)

</div>

---

## Why

TE's FX29 is a force sensor under 20 mm across that talks over four wires. Reading it is easy. Giving it
a new address, so that several can share one bus, is not: the sensor only listens for 6 ms after it
powers on. This driver does both, and it comes with a software sensor so you can try everything on a
computer with nothing plugged in.

## Demo

<a href="docs/media/film.mp4"><img src="docs/media/press.webp" width="100%" alt="A steel rod presses the sensor and the reading climbs to 140 newtons"></a>

**[Watch the 20-second film](docs/media/film.mp4)** (1080p, 60 fps)

<img src="docs/media/store/1.jpg" width="24%" alt="Force, under 20 mm across"> <img src="docs/media/store/2.jpg" width="24%" alt="Press it. Read newtons."> <img src="docs/media/store/3.jpg" width="24%" alt="You have 6 ms to rename it"> <img src="docs/media/store/4.jpg" width="24%" alt="Eight sensors. One bus.">

The sensor is a 3D model drawn from the datasheet's dimensions. The readings and timings come from the
real driver code talking to the [simulated sensor](docs/SENSOR_MODEL.md).

## What it does

- **Read and log** force at a chosen sampling interval, saved as CSV with elapsed time
- **Calibrate** in two steps: zero with no load, then scale with a known weight. The result is saved and reused
- **Plot** the recorded curve to PNG when you stop with `Ctrl+C`
- **Change the I²C address**, so several sensors can share one bus
- **Check several sensors** at once for missing or stuck readings
- **Simulate** the sensor with `--simulate`

## Try it without hardware

```bash
git clone https://github.com/evernerve/FX29-Python.git
cd FX29-Python
./create_venv.sh
source .sensor/bin/activate
python main.py --simulate
```

Choose `2`, press Enter for the default address and interval, then answer `no` to calibration. Simulated force is printed until you press `Ctrl+C`. The CSV and plot are written to `logs/` with a `simulated_` prefix.

## Run on a Raspberry Pi

Enable I²C (`sudo raspi-config`, Interface Options, I2C), install as above, then run `python main.py`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/wiring-dark.png">
  <img src="docs/media/wiring-light.png" width="100%" alt="Four wires between the Raspberry Pi header and the sensor. Power comes from GPIO4 so the driver can restart it.">
</picture>

The address change power-cycles the sensor through GPIO4. Reading does **not** drive that pin, so to read force, power the sensor from 3.3 V (pin 1) or set GPIO4 high first. Check the pinout of your exact part against its [datasheet](https://www.te.com/en/product-CAT-FSE0006.html).

To check a set of sensors, edit the address list in `lib/sanity_check.py` and run `python -m lib.sanity_check`.

## Changing the address

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/address-change-timing-dark.png">
  <img src="docs/media/address-change-timing-light.png" width="100%" alt="Timing of an address change. The sensor listens for 6 ms after power-on, then the driver reads, writes and signs the new address before a restart.">
</picture>

The driver switches the sensor off and on, sends the opening command inside the window, writes the new
address and restarts the sensor to check it. In `main.py`, choose `1`.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/architecture-dark.png">
  <img src="docs/media/architecture-light.png" width="100%" alt="main.py calls the reader and the address changer, both use FX29Sensor, which talks to the real bus or to the simulator.">
</picture>

A reading is two bytes. The top two bits are status bits and the lower 14 bits are the count, which becomes force as `(count - zero_offset) * sensitivity`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/data-frame-dark.png">
  <img src="docs/media/data-frame-light.png" width="100%" alt="Two status bits and a 14-bit count make up a reading. 9,810 counts become 140 newtons.">
</picture>

Every sensor has its own zero, which is why calibration comes first:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/calibration-dark.png">
  <img src="docs/media/calibration-light.png" width="100%" alt="The datasheet allows a zero between 300 and 1,700 counts, which can read as 11 newtons.">
</picture>

| Path | Purpose |
|---|---|
| `lib/FX29Sensor.py` | Sensor driver: reading, calibration, address change |
| `lib/i2c_bus.py` | Real I²C bus with a plain read |
| `lib/signal_reader.py` | Interactive logging session and saved calibration |
| `lib/plotter.py` | Force-over-time plot |
| `lib/address_changer.py` | Interactive address change |
| `lib/sanity_check.py` | Batch check of several addresses |
| `lib/simulator.py` | Software model of the sensor, [built from the datasheets](docs/SENSOR_MODEL.md) |
| `tools/visuals/render.sh` | Rebuilds the pictures and the film |
| `data/calibration_data.json` | Calibration from the original sensor. Recalibrate for yours |

### The sensor, to scale

<img src="docs/media/technical-drawing-blueprint.png" width="100%" alt="Technical drawing of the FX29 with dimensions in millimetres and the pin table">

## Tests

```bash
pip install pytest
pytest
```

The tests run against the simulator. They check the software logic, not electrical behaviour or timing.

## Limitations

- **Hardware testing.** The original driver was developed and tested on real FX29 sensors with a Raspberry Pi. The later fixes, including the reworked address change, have only run on the simulator, so check them on your setup first.
- **Status bits** are removed from readings. A diagnostic condition is logged as a warning, not treated as an error, because the saved calibration shows the original sensor reporting one.
- **Address change writes to the sensor's EEPROM.** It follows TE's application note for its digital pressure sensors, which does not list the FX29. A wrong write can leave a sensor unreachable.
- The load pattern in the simulator is made up. [docs/SENSOR_MODEL.md](docs/SENSOR_MODEL.md) lists what the model covers and leaves out.
