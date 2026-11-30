"""Test af REST API'et og rollerne. Databasen erstattes af falske data."""

import os

from api.routes import create_app
from db import repository

os.environ["API_TOKENS"] = "token-sundhed:sundhedspersonale:1,token-admin:admin:2"
repository.hent_maalinger = lambda: [{"puls": 72}]

SUNDHED = {"Authorization": "Bearer token-sundhed"}
ADMIN = {"Authorization": "Bearer token-admin"}

client = create_app(udlever=lambda dosis_id, godkendt_af: True,
                    send_paamindelse=lambda borger_id: True).test_client()


def test_uden_token_giver_401():
    assert client.get("/api/maalinger").status_code == 401


def test_med_token_giver_200():
    assert client.get("/api/maalinger", headers=SUNDHED).status_code == 200


def test_admin_maa_ikke_godkende_akut():
    assert client.post("/api/akut/3/godkend", headers=ADMIN).status_code == 403


def test_sundhedspersonale_maa_godkende_akut():
    assert client.post("/api/akut/3/godkend", headers=SUNDHED).status_code == 201
