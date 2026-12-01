# SmartCare+ dashboard

Web-dashboard og REST API til sundhedspersonale. Kører som en del af serveren
og startes fra `raspberry_pi_server/main.py`, ikke fra `app.py` alene.

## Funktioner

- Login med brugernavn og adgangskode (medarbejdere i tabellen `employee`)
- Valg af borger med seneste puls, temperatur og batteri
- Dagens doser med status: Udleveret, Afventer eller Planlagt
- Alarmer ved doser, der ikke er udleveret 10 min efter tidspunktet
- Kun sundhedspersonale: godkend og udlevér akutte doser og send påmindelse
  til borgerens armbånd
- REST API under `/api/` beskyttet med bearer token (`POST /api/token`)

## Start

Fra mappen `raspberry_pi_server` med en udfyldt `.env`:

```bash
python -m venv venv
source venv/bin/activate
pip install -r dashboard/requirements.txt
python main.py
```

Åbn derefter `https://<pi-adresse>/`. Kræver Python 3.14 (t-strings i SQL).
