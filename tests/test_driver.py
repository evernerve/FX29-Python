"""Tests run against the simulated sensor. They do not replace a hardware test."""
import builtins
import csv

import pytest

import main as cli
from lib.FX29Sensor import FX29Sensor
from lib.address_changer import change_sensor_address
from lib.sanity_check import sanity_check_sensors
from lib.signal_reader import load_calibration, log_force_data_to_csv, save_calibration
from lib.simulator import SimulatedBus


def make(profile=lambda t: 0.0, address=0x28):
    bus = SimulatedBus(address=address, profile=profile, noise_counts=0)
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
    assert sensor.calibrate(bus.hold)
    bus.hold(newtons)
    assert sensor.read_force() == pytest.approx(newtons, abs=0.05)


def test_calibration_fails_if_reading_does_not_change(monkeypatch):
    _, sensor = make()
    answers(monkeypatch, "", "100", "")
    assert not sensor.calibrate()


def test_address_change():
    bus, sensor = make()
    assert sensor.change_address(0x28, 0x31)
    assert bus.address == 0x31
    assert FX29Sensor(device_address=0x31, **bus.hardware()).read_raw_value() == 1000


def test_address_change_writes_nothing_after_a_bad_read():
    bus, sensor = make()
    bus.read_i2c_block_data = lambda *a: [0x00, 0x00, 0x00]
    before = bus.word_02
    assert sensor.change_address(0x28, 0x31) is False
    assert bus.word_02 == before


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
    bus = SimulatedBus(address=0x11, profile=lambda t: 0.0)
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
