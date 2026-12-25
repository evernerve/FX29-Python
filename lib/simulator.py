"""
A software stand-in for the FX29 and the Raspberry Pi pins it uses.

It lets the driver run on any computer. The data is SIMULATED: the model
follows what this driver sends and expects, so it cannot show that the driver
works with a real sensor.
"""
import math
import random
import time

ZERO_COUNTS = 1000       # datasheet typical output at no load
SPAN_COUNTS = 14000      # datasheet typical: full scale reads 15000
RANGE_NEWTONS = 222.4    # a 50 lbf part


def press_and_release(t):
    """Force in Newtons at time t: repeated presses of different strength."""
    cycle, phase = divmod(t, 4.0)
    peak = (60.0, 140.0, 95.0)[int(cycle) % 3]
    if phase < 0.6:
        return 0.0
    if phase < 1.2:
        return peak * 0.5 * (1 - math.cos(math.pi * (phase - 0.6) / 0.6))
    if phase < 2.8:
        return peak
    if phase < 3.4:
        return peak * 0.5 * (1 + math.cos(math.pi * (phase - 2.8) / 0.6))
    return 0.0


class SimulatedGPIO:
    BCM = "BCM"
    OUT = "OUT"
    LOW = 0
    HIGH = 1

    def __init__(self, bus):
        self.bus = bus

    def setmode(self, mode):
        pass

    def setup(self, pin, mode):
        pass

    def output(self, pin, value):
        if value == self.HIGH:
            self.bus.power_cycle()


class SimulatedBus:
    """Implements the three SMBus calls the driver makes."""

    def __init__(self, address=0x28, profile=press_and_release,
                 clock=time.monotonic, noise_counts=4.0, seed=29):
        self.address = address
        self.profile = profile
        self.clock = clock
        self.noise_counts = noise_counts
        self.random = random.Random(seed)
        self.start = clock()
        self.held = None
        self.command_mode = False
        self.word_02 = (0b011 << 10) | (address << 3)

    def hardware(self):
        """Keyword arguments that connect an FX29Sensor to this simulation."""
        return {"bus": self, "gpio": SimulatedGPIO(self)}

    def nominal_calibration(self):
        return ZERO_COUNTS, RANGE_NEWTONS / SPAN_COUNTS

    def hold(self, newtons):
        """Keep a fixed weight on the sensor (used during calibration)."""
        self.held = newtons

    def release(self):
        """Remove the fixed weight and restart the load profile."""
        self.held = None
        self.start = self.clock()

    def counts(self):
        force = self.held if self.held is not None else self.profile(self.clock() - self.start)
        value = ZERO_COUNTS + force * SPAN_COUNTS / RANGE_NEWTONS
        value += self.random.gauss(0, self.noise_counts)
        return max(0, min(0x3FFF, round(value)))

    def power_cycle(self):
        self.command_mode = False
        self.address = (self.word_02 >> 3) & 0x7F

    def _check(self, address):
        if address != self.address:
            raise OSError(121, f"no simulated device at {hex(address)}")

    def read_byte(self, address):
        self._check(address)
        return self.counts() >> 8

    def read_i2c_block_data(self, address, register, length):
        self._check(address)
        if self.command_mode:
            return [0x5A, self.word_02 >> 8, self.word_02 & 0xFF][:length]
        value = self.counts()
        return [value >> 8, value & 0xFF][:length]

    def write_i2c_block_data(self, address, register, data):
        self._check(address)
        if register == 0xA0:
            self.command_mode = True
        elif register == 0x80:
            self.command_mode = False
        elif register == 0x42 and self.command_mode:
            self.word_02 = (data[0] << 8) | data[1]
