# FX29 force sensor driver (Raspberry Pi, I²C)

Python tools for TE Connectivity's FX29 load cell: read force in Newtons, calibrate with a known weight, log to CSV, plot the curve and change a sensor's I²C address. A built-in simulator lets everything run on a computer with no sensor.

![Animated demo of the driver reading a simulated FX29](docs/images/demo.gif)

> **The demo is simulated.** It shows the real driver code reading a software model of the sensor. The original driver was tested on real FX29 sensors; the changes made since then have only run on the simulator.

## Features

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

![Wiring between the Raspberry Pi and the sensor](docs/images/wiring.svg)

The address change power-cycles the sensor through GPIO4. Reading does **not** drive that pin, so to read force, power the sensor from 3.3 V (pin 1) or set GPIO4 high first. Check the pinout of your exact part against its [datasheet](https://www.te.com/en/product-CAT-FSE0006.html).

To check a set of sensors, edit the address list in `lib/sanity_check.py` and run `python -m lib.sanity_check`.

## How it works

```mermaid
flowchart LR
    CLI[main.py menu] --> R[signal_reader]
    CLI --> A[address_changer]
    R --> S[FX29Sensor]
    A --> S
    R --> P[plotter]
    S -->|SMBus| HW[(FX29 on I²C)]
    S -.->|--simulate| SIM[(simulator)]
```

A reading is two bytes. The top two bits are status bits and the lower 14 bits are the count, which becomes force as `(count - zero_offset) * sensitivity`.

| Path | Purpose |
|---|---|
| `lib/FX29Sensor.py` | Sensor driver: reading, calibration, address change |
| `lib/i2c_bus.py` | Real I²C bus with a plain read |
| `lib/signal_reader.py` | Interactive logging session and saved calibration |
| `lib/plotter.py` | Force-over-time plot |
| `lib/address_changer.py` | Interactive address change |
| `lib/sanity_check.py` | Batch check of several addresses |
| `lib/simulator.py` | Software model of the sensor, [built from the datasheets](docs/SENSOR_MODEL.md) |
| `data/calibration_data.json` | Calibration from the original sensor. Recalibrate for yours |
| `tools/make_demo.py` | Renders the demo (needs Pillow and ffmpeg) |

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
