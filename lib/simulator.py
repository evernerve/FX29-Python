"""
A software stand-in for the FX29 and the Raspberry Pi pins it uses.

The data is SIMULATED. Behaviour follows the FX29 datasheet (TE, rev. A5) and,
for the digital interface, the ZSC31014 signal conditioner datasheet (rev.
1.64), plus TE's note on changing the I2C address. The FX29 datasheet does not name its chip: ZSC31014 is inferred from the
matching status bits and command set. See docs/SENSOR_MODEL.md for what is
covered, what is left out and what the documents do not settle.
"""
import math
import random
import time

LBF_TO_NEWTON = 4.448222
ZERO_COUNTS = 1000           # FX29: typical output at no load (300 to 1700)
FULL_SCALE_COUNTS = 15000    # FX29: typical output at rated load (14300 to 15700)

NORMAL, COMMAND, STALE, DIAGNOSTIC = 0b00, 0b01, 0b10, 0b11

UPDATE_PERIOD = 0.003        # FX29 response time without sleep mode
SLEEP_RESPONSE = 0.0084      # FX29 response time with sleep mode
COMMAND_WINDOW = {False: 0.006, True: 0.0015}    # after power-on, by EEPROM lock
STARTUP_TIME = {False: 0.0084, True: 0.0032}     # until first data, by EEPROM lock
EEPROM_BUSY = 0.015          # EEPROM write, and Start_NOM after a write

START_CM, START_NOM = 0xA0, 0x80
READ_WORDS, WRITE_WORDS = range(0x00, 0x14), range(0x40, 0x54)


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
            self.bus.power_on()
        else:
            self.bus.power_off()


class SimulatedBus:
    """One sensor on the bus, with the SMBus calls the driver makes."""

    def __init__(self, address=0x28, range_lbf=50, sleep_mode=False,
                 profile=press_and_release, clock=time.monotonic,
                 noise_counts=4.0, seed=29):
        self.range_newtons = range_lbf * LBF_TO_NEWTON
        self.sleep_mode = sleep_mode
        self.profile = profile
        self.clock = clock
        self.noise_counts = noise_counts
        self.random = random.Random(seed)
        self.held = None
        self.fault = False       # set to True to imitate a broken sensor bridge

        self.eeprom = [0] * 0x14
        self.eeprom[0x02] = (0b011 << 10) | (address << 3)   # address locked
        self.signature_ok = True

        self.start = clock()
        self.powered = False
        self.power_on()
        self.ready_at = self.start   # already powered for a while

    def hardware(self):
        """Keyword arguments that connect an FX29Sensor to this simulation."""
        return {"bus": self, "gpio": SimulatedGPIO(self)}

    def nominal_calibration(self):
        return ZERO_COUNTS, self.range_newtons / (FULL_SCALE_COUNTS - ZERO_COUNTS)

    def hold(self, newtons):
        """Keep a fixed weight on the sensor (used during calibration)."""
        self.held = newtons

    def release(self):
        """Remove the fixed weight and restart the load profile."""
        self.held = None
        self.start = self.clock()
        self.sample_id = None    # the next read measures the unloaded sensor

    # Power and EEPROM ------------------------------------------------------

    def power_on(self):
        if self.powered:
            return
        now = self.clock()
        word = self.eeprom[0x02]     # settings are loaded at power-on only
        self.powered = True
        self.comm_lock = (word >> 10) & 0b111
        self.address = (word >> 3) & 0x7F
        self.eeprom_locked = (word >> 13) == 0b011
        self.diagnostic = not self.signature_ok
        self.command_mode = False
        self.response = None
        self.powered_at = now
        self.ready_at = now + STARTUP_TIME[self.eeprom_locked]
        self.busy_until = now
        self.pending = None
        self.sample = None
        self.sample_id = None

    def power_off(self):
        if self.powered:
            self._finish()           # anything still unfinished is lost
            self.pending = None
            self.powered = False

    def _finish(self):
        """Commit an EEPROM operation whose time has passed."""
        if self.pending and self.clock() >= self.busy_until:
            kind, word, value = self.pending
            if kind == "write":
                self.eeprom[word] = value
            else:
                self.signature_ok = True
            self.pending = None

    # I2C -------------------------------------------------------------------

    def _check(self, address):
        # With the address unlocked the chip answers to every address.
        if not self.powered or (self.comm_lock == 0b011 and address != self.address):
            raise OSError(121, f"no simulated device at {hex(address)}")
        self._finish()

    def _measure(self):
        force = self.held if self.held is not None else self.profile(self.clock() - self.start)
        span = FULL_SCALE_COUNTS - ZERO_COUNTS
        value = ZERO_COUNTS + force * span / self.range_newtons
        value += self.random.gauss(0, self.noise_counts)
        return max(0, min(0x3FFF, round(value)))

    def _data_fetch(self):
        """Return (status, count) as the next plain read would."""
        now = self.clock()
        if self.sleep_mode:
            if self.sample_id is None or self.sample_id == "fetched":
                # Any read wakes the chip and starts a measurement.
                self.sample_id, self.ready_at = "measuring", now + SLEEP_RESPONSE
                status, value = STALE, self.sample or 0
            elif now < self.ready_at:
                status, value = STALE, self.sample or 0
            else:
                self.sample, self.sample_id = self._measure(), "fetched"
                status, value = NORMAL, self.sample
        elif now < self.ready_at:
            status, value = STALE, 0
        else:
            number = int((now - self.powered_at) / UPDATE_PERIOD)
            status = STALE if number == self.sample_id else NORMAL
            if status == NORMAL:
                self.sample, self.sample_id = self._measure(), number
            value = self.sample
        if self.fault or self.diagnostic:
            status = DIAGNOSTIC
        return status, value

    def _read(self, length):
        if self.command_mode:
            data = self.response or [COMMAND << 6, 0, 0]
        else:
            status, value = self._data_fetch()
            data = [(status << 6) | (value >> 8), value & 0xFF]
        # Temperature bytes are not modelled.
        return (data + [0] * length)[:length]

    def read_byte(self, address):
        self._check(address)
        return self._read(1)[0]

    def fetch(self, address, length):
        self._check(address)
        return self._read(length)

    def read_i2c_block_data(self, address, register, length):
        # The register byte alone is not a complete command, so it is ignored.
        self._check(address)
        return self._read(length)

    def write_i2c_block_data(self, address, command, data):
        self._check(address)
        now = self.clock()
        if len(data) != 2 or now < self.busy_until:
            return                   # commands are 3 bytes; busy chips ignore them
        if not self.command_mode:
            if command == START_CM and now - self.powered_at <= COMMAND_WINDOW[self.eeprom_locked]:
                self.command_mode, self.response = True, None
            return
        if command in READ_WORDS:
            value = self.eeprom[command]
            self.response = [0x5A, value >> 8, value & 0xFF]
        elif command in WRITE_WORDS and not self.eeprom_locked:
            self.signature_ok = False    # stale until Start_NOM completes
            self.pending = ("write", command - 0x40, (data[0] << 8) | data[1])
            self.busy_until = now + EEPROM_BUSY
        elif command == START_NOM:
            self.command_mode = False
            if not self.signature_ok:
                self.pending = ("signature", None, None)
                self.busy_until = now + EEPROM_BUSY
