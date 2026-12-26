"""Runs the real driver against the simulator on a virtual clock and records
everything the pictures show. Usage: python trace.py path/to/FX29-Python"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
import lib.FX29Sensor as drv
from lib.simulator import SimulatedBus, SimulatedGPIO
from lib.sanity_check import main as _sanity  # noqa: F401  (addresses are listed there)

BIT = 1 / 100_000          # drawn at the Pi's default 100 kHz


class Clock:
    now = 0.0
    def __call__(self): return self.now
    def sleep(self, s): self.now += s


clock = Clock()
drv.time.sleep = clock.sleep
events = []


class Bus(SimulatedBus):
    def _log(self, kind, address, data):
        start = clock.now
        clock.now += (len(data) + 1) * 9 * BIT + 2 * BIT
        events.append(dict(kind=kind, t0=start * 1e3, t1=clock.now * 1e3, address=address, data=data))
    def write_i2c_block_data(self, a, c, d):
        super().write_i2c_block_data(a, c, d); self._log("write", a, [c, *d])
    def fetch(self, a, n):
        r = super().fetch(a, n); self._log("read", a, r); return r


class Gpio(SimulatedGPIO):
    def output(self, pin, v):
        events.append(dict(kind="power", t0=clock.now * 1e3, on=bool(v))); super().output(pin, v)


bus = Bus(address=0x28, clock=clock)
sensor = drv.FX29Sensor(bus=bus, gpio=Gpio(bus))
with contextlib.redirect_stdout(io.StringIO()):
    assert sensor.change_address(0x28, 0x31)
assert bus.address == 0x31
on = next(e["t0"] for e in events if e["kind"] == "power" and e["on"])
events = [{**e, "t0": round(e["t0"] - on, 4), **({"t1": round(e["t1"] - on, 4)} if "t1" in e else {})} for e in events]
for e in events: print(e)

# A press, read by the driver at 60 Hz: the force is the one the 3D shot uses.
def ease(t):
    t = min(max(t, 0), 1); return t**3 * (t * (6 * t - 15) + 10)
def force(t):
    if t < 0.5: return 0.0
    if t < 1.3: return 140 * ease((t - 0.5) / 0.8)
    if t < 2.5: return 140.0
    if t < 3.1: return 140 * (1 - ease((t - 2.5) / 0.6))
    return 0.0
b2 = SimulatedBus(profile=force, clock=clock); s2 = drv.FX29Sensor(**b2.hardware())
s2.zero_offset, s2.sensitivity = b2.nominal_calibration()
b2.start = t0 = clock.now; press = []
for f in range(216):
    clock.now = t0 + f / 60 + 1e-6
    n = s2.read_raw_value(); press.append([n, round((n - s2.zero_offset) * s2.sensitivity, 3), s2.status])
cal = json.load(open(sys.argv[1] + "/data/calibration_data.json"))
open("html/trace.js", "w").write("const TRACE=" + json.dumps(dict(events=events, press=press, calibration=cal, sensitivity=s2.sensitivity)) + ";\n")
print(press[100], cal)
