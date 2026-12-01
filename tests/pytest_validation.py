"""Test af valideringen af beskeder fra armbåndet og pilleboksen."""

from db.repository import validate_measurement, validate_rfid


def test_valid_measurement():
    measurement = validate_measurement("ID:1;HR:72;TEMP:33.4;BAT:87")
    assert measurement["pulse"] == 72


def test_pulse_too_high():
    assert validate_measurement("ID:1;HR:300;TEMP:33.4;BAT:87") is None


def test_missing_fields():
    assert validate_measurement("ID:1;HR:72") is None


def test_valid_rfid():
    assert validate_rfid("RFID:A3 4F 12 9C") == "A3 4F 12 9C"


def test_rfid_read_error():
    assert validate_rfid("RFID:00 00 00 00") is None
