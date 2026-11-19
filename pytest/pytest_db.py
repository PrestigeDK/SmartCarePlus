"""Test af regex-valideringen."""

from db.repository import valider_kvittering, valider_maaling, valider_rfid


def test_gyldig_maaling():
    assert valider_maaling("ID:1;HR:72;TEMP:33.4;BAT:87") == {
        "enhed_id": 1, "puls": 72, "hudtemperatur": 33.4, "batteri": 87,
    }


def test_ugyldig_maaling():
    assert valider_maaling("ID:1;HR:72") is None                        # felter mangler
    assert valider_maaling("ID:1;HR:300;TEMP:33.4;BAT:87") is None      # puls for høj
    assert valider_maaling("ID:1;HR:72;TEMP:33.4;BAT:87;DROP") is None  # ekstra tekst


def test_rfid():
    assert valider_rfid("RFID:A3 4F 12 9C") == "A3 4F 12 9C"
    assert valider_rfid("RFID:00 00 00 00") is None  # fejllæsning


def test_kvittering():
    assert valider_kvittering("UDLEVERET:12") == 12
    assert valider_kvittering("UDLEVERET:abc") is None