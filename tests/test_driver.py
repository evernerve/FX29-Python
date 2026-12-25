"""Tests run against the simulated sensor. They do not replace a hardware test."""
import builtins
import csv

import pytest

import lib.FX29Sensor
import main as cli
from lib.FX29Sensor import FX29Sensor
from lib.address_changer import change_sensor_address
from lib.sanity_check import sanity_check_sensors
from lib.signal_reader import load_calibration, log_force_data_to_csv, save_calibration
from lib.simulator import DIAGNOSTIC, NORMAL, STALE, SimulatedBus


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        self.now += 0.00001     # every look at the clock costs a little time
        return self.now

    def sleep(self, seconds):
        self.now += seconds


clock = Clock()


@pytest.fixture(autouse=True)
def virtual_time(monkeypatch):
    monkeypatch.setattr(lib.FX29Sensor.time, "sleep", clock.sleep)


def make(profile=lambda t: 0.0, address=0x28):
    bus = SimulatedBus(address=address, profile=profile, clock=clock, noise_counts=0)
    return bus, FX29Sensor(device_address=address, **bus.hardware())


def answers(monkeypatch, *replies):
    queue = iter(replies)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(queue))


def test_status_bits_are_removed_from_readings():
    bus, sensor = make()
    bus.read_i2c_block_data = lambda *a: [0xC5, 0xC8]
    assert sensor.read_raw_value() == 0x05C8


@pytest.mark.parametrize("newtons", [0.0, 50.0, 200.0])
def test_calibrate_then_read(monkeypatch, newtons):
    bus, sensor = make()
    answers(monkeypatch, "", "100", "")
    apply = lambda n: (bus.hold(n), clock.sleep(0.01))
    assert sensor.calibrate(apply)
    bus.hold(newtons)
    clock.sleep(0.01)
    assert sensor.read_force() == pytest.approx(newtons, abs=0.05)


def test_calibration_fails_if_reading_does_not_change(monkeypatch):
    _, sensor = make()
    answers(monkeypatch, "", "100", "")
    assert not sensor.calibrate()


def test_address_change():
    bus, sensor = make()
    assert sensor.change_address(0x28, 0x31)
    assert bus.address == 0x31
    clock.sleep(0.01)
    moved = FX29Sensor(device_address=0x31, **bus.hardware())
    assert moved.read_raw_value() == 1000
    assert moved.status != DIAGNOSTIC


@pytest.mark.parametrize("old_word", [0x0D40, 0x2D45, 0xCD42])
def test_new_word_02_matches_te_example_code(old_word):
    bus, sensor = make()
    bus.eeprom[0x02] = old_word
    assert sensor.change_address(0x28, 0x36)
    assert bus.eeprom[0x02] == (old_word & 0xE007) + (0x36 << 3) + 0xC00


def test_fetch_is_a_plain_read(monkeypatch):
    smbus2 = pytest.importorskip("smbus2")
    from lib.i2c_bus import I2CBus
    sent = []
    monkeypatch.setattr(smbus2.SMBus, "i2c_rdwr", lambda self, *messages: sent.extend(messages))
    assert len(I2CBus().fetch(0x28, 3)) == 3
    assert [(m.addr, m.flags, m.len) for m in sent] == [(0x28, 1, 3)]


def test_address_change_writes_nothing_after_a_bad_read():
    bus, sensor = make()
    bus.fetch = lambda *a: [0x00, 0x00, 0x00]
    before = list(bus.eeprom)
    assert sensor.change_address(0x28, 0x31) is False
    assert bus.eeprom == before


@pytest.mark.parametrize("bad", ["zz", "0x80", "0x00"])
def test_address_changer_rejects_invalid_addresses(monkeypatch, bad):
    bus, _ = make()
    answers(monkeypatch, "", bad)
    change_sensor_address(**bus.hardware())
    assert bus.address == 0x28


def test_csv_logs_elapsed_time(monkeypatch, tmp_path):
    _, sensor = make()
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 3:
            raise KeyboardInterrupt

    monkeypatch.setattr("lib.signal_reader.time.sleep", sleep)
    path = tmp_path / "data.csv"
    log_force_data_to_csv(sensor, 0.5, path)
    rows = list(csv.reader(path.open()))
    assert rows[0] == ["Time (s)", "Force (N)"]
    assert len(rows) == 4


def test_calibration_round_trip_and_old_format(tmp_path):
    path = tmp_path / "cal.json"
    assert load_calibration(path) is None
    save_calibration(1480.375, 0.0136, path)
    assert load_calibration(path) == (1480.375, 0.0136)
    save_calibration(50632.375, 0.0136, path)
    assert load_calibration(path) == (1480.375, 0.0136)


def test_sanity_check(monkeypatch):
    monkeypatch.setattr("lib.sanity_check.time.sleep", lambda s: None)
    bus = SimulatedBus(address=0x11, profile=lambda t: 0.0, clock=clock)
    assert sanity_check_sensors([0x11, 0x12], **bus.hardware()) == {"0x11": "works", "0x12": "no values"}


@pytest.mark.parametrize("choice, called", [("1", "change_sensor_address"), ("2", "read_sensor_force")])
def test_menu_runs_what_it_says(monkeypatch, tmp_path, choice, called):
    seen = []
    for name in ("change_sensor_address", "read_sensor_force"):
        monkeypatch.setattr(cli, name, lambda name=name, **kw: seen.append(name))
    monkeypatch.setattr("sys.argv", ["main.py", "--simulate"])
    monkeypatch.chdir(tmp_path)
    answers(monkeypatch, choice)
    cli.main()
    assert seen == [called]


def test_status_bits_follow_the_datasheet():
    bus, sensor = make()
    clock.sleep(0.01)
    assert bus.read_i2c_block_data(0x28, 0, 2)[0] >> 6 == NORMAL
    assert bus.read_i2c_block_data(0x28, 0, 2)[0] >> 6 == STALE
    bus.fault = True
    sensor.read_raw_value()
    assert sensor.status == DIAGNOSTIC


def test_command_mode_is_only_accepted_right_after_power_on():
    bus, _ = make()
    clock.sleep(0.01)
    bus.write_i2c_block_data(0x28, 0xA0, [0, 0])
    assert not bus.command_mode


def test_cutting_power_too_soon_after_a_write_causes_a_diagnostic(monkeypatch):
    """With the 10 ms waits the driver used before, the signature is never saved."""
    monkeypatch.setattr(lib.FX29Sensor, "EEPROM_WAIT", 0.010)
    bus, sensor = make()
    sensor.change_address(0x28, 0x31)
    clock.sleep(0.01)
    moved = FX29Sensor(device_address=0x31, **bus.hardware())
    moved.read_raw_value()
    assert moved.status == DIAGNOSTIC


def test_sleep_mode_needs_a_wake_up_read():
    bus = SimulatedBus(sleep_mode=True, profile=lambda t: 0.0, clock=clock, noise_counts=0)
    assert bus.read_i2c_block_data(0x28, 0, 2)[0] >> 6 == STALE
    clock.sleep(0.01)
    assert bus.read_i2c_block_data(0x28, 0, 2) == [0x03, 0xE8]
