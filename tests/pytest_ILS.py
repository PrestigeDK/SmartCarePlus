"""Test af beregningerne i ESP32-koden.

"""

import sys
import types

sys.modules["machine"] = types.SimpleNamespace(ADC=None, Pin=None)
sys.modules["mfrc522"] = types.SimpleNamespace(MFRC522=None)

from components.rfid_rc522 import format_uid 
from sensors.lipo_battery import voltage_to_percent  
from sensors.lmt87 import millivolt_to_celsius  
from sensors.pulsesensor import count_beats 


def test_temperatur():
    assert millivolt_to_celsius(2637) == 0


def test_puls_taeller_slag():
    assert count_beats([1000, 2600, 1000, 2600, 1000], threshold=2500) == 2


def test_batteri():
    assert voltage_to_percent(4.2) == 100
    assert voltage_to_percent(3.0) == 0   


def test_rfid_uid():
    assert format_uid(bytes([0xA3, 0x4F, 0x12, 0x9C, 0x00])) == "A3 4F 12 9C"
