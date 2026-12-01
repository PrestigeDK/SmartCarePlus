# SmartCare+

SmartCare+ er en proof of concept på et IoMT-system (Internet of Medical Things) til borgere, der får medicin i eget hjem. Systemet udleverer medicin automatisk på planlagte tidspunkter, minder borgeren om at tage den og måler løbende puls og hudtemperatur. Sundhedspersonale kan følge med og godkende akut medicin via et web-dashboard.

Projektet er udviklet på 3. semester af Sundhedsteknologi.

## Funktioner

- **Automatisk medicinudlevering:** en pilleboks med fire rum drejer til næste rum, når en planlagt dosis er forfalden (inden for få sekunder).
- **Akut medicin med godkendelse:** ét rum er reserveret til akut medicin, som kun udleveres, når sundhedspersonale har godkendt det med RFID-brik eller via dashboardet.
- **Påmindelser:** armbåndet vibrerer, når det er tid til medicin, eller når personalet sender en påmindelse.
- **Vitale målinger:** armbåndet måler puls, hudtemperatur og batteriniveau og sender målingerne hvert 30. sekund.
- **Dashboard og REST API:** personalet ser målinger, dagens doser og alarmer for manglende udlevering. API'et er beskyttet med bearer tokens og roller.
- **Drift:** automatisk genstart af tjenester ved fejl og daglig krypteret backup til Azure.

## Systemarkitektur

```text
 ┌──────────────────┐   MQTT over TLS (8883)   ┌──────────────────────────────┐
 │  Armbånd (ESP32) │ ───── målinger ────────► │      Raspberry Pi 4B         │
 │  puls, temp,     │ ◄──── påmindelser ────── │                              │
 │  vibration       │                          │  Mosquitto (MQTT-broker)     │
 └──────────────────┘                          │  Python-server (main.py)     │
                                               │   ├─ planlægger              │
 ┌──────────────────┐   UART (115200 baud)     │   ├─ MQTT- og UART-tråde     │
 │ Pilleboks (ESP32)│ ◄──── DISPENSE ───────── │   └─ Flask: dashboard + API  │
 │  stepmotor, RFID │ ───── kvittering, RFID ► │  PostgreSQL                  │
 │  LCD             │                          └──────────────┬───────────────┘
 └──────────────────┘                                         │ HTTPS (443)
                                                ┌─────────────┴──────────────┐
                                                │ Browser: dashboard og API  │
                                                └────────────────────────────┘
```

Serveren kører fire tråde: MQTT- og UART-trådene lægger indkommende beskeder i en fælles kø, en worker validerer og gemmer dem, og en planlægger tjekker hvert 10. sekund for forfaldne doser. Flask kører i hovedtråden.

## Hardware

### Armbånd (ESP32-WROOM-32U)

| Komponent | GPIO | Bemærkning |
|---|---|---|
| PulseSensor (World Famous Electronics) | 39 | ADC1, samples ved ca. 50 Hz |
| LMT87 temperatursensor | 36 | ADC1, gennemsnit af 16 målinger |
| LiPo 3,7 V via spændingsdeler (2 × 100 kΩ) | 35 | Batteriniveau i procent |
| FIT0774 vibrationsmotor via BC547 | 25 | Flyback-diode 1N4148 over motoren |
| LF33ABV spændingsregulator | – | 3,3 V fra LiPo-batteriet |

### Pilleboks (ESP32-DevKitC-V4 på Educaboard)

| Komponent | GPIO | Bemærkning |
|---|---|---|
| 28BYJ-48 stepmotor via ULN2003A | 16, 17, 18, 19 | IN1-IN4, 5 V fra Raspberry Pi |
| RC522 RFID-læser (SPI) | SCK 14, MOSI 13, MISO 12, SDA 15, RST 2 | Læser 4-byte UID |
| 20x4 LCD (HD44780, 4-bit) | RS 27, E 25, D4-D7 33/32/21/22, kontrast 23 | Educaboardets indbyggede display |
| UART til Raspberry Pi | TX 1, RX 3 | Til Pi'ens GPIO15 (pin 10) og GPIO14 (pin 8) |

Karrusellen har fire rum á 90°: ét nød-rum og tre rum til planlagte doser. Positionen gemmes på ESP32'en, så den huskes efter en genstart.

### Server

Raspberry Pi 4B med PostgreSQL, Mosquitto og Python 3.14.

## Mappestruktur

```text
SmartCarePlus/
├── esp32_armbaand/                 # MicroPython til armbåndet
│   ├── main.py                     # Måler, sender og lytter efter påmindelser
│   ├── sensors/                    # pulsesensor.py, lmt87.py, lipo_battery.py
│   ├── actuators/                  # vibration_motor.py
│   └── communication/              # wifi_connection.py, mqtt_connection.py
│
├── esp32_pilleboks/                # MicroPython til pilleboksen
│   ├── main.py                     # Kommandoer fra Pi'en, udlevering og RFID
│   ├── components/                 # stepper_motor.py, carousel.py, rfid_rc522.py, lcd_display.py
│   └── communication/              # uart_connection.py
│
├── raspberry_pi_server/            # Python-server på Raspberry Pi
│   ├── main.py                     # Starter tråde, planlægger og Flask
│   ├── mqtt/                       # Forbindelse til Mosquitto
│   ├── uart/                       # Forbindelse til pilleboksen
│   ├── db/                         # schema.sql, init_db.py, connection.py, repository.py
│   ├── dashboard/                  # Flask-app, templates og CSS
│   └── scripts/                    # health_check.sh, backup_smartcare.sh, cron-opsætning
│
└── tests/                          # pytest-tests
```

## Kommunikation

Alle beskeder er ASCII-tekst. UART sender én besked pr. linje.

| Fra → Til | Kanal | Besked | Betydning |
|---|---|---|---|
| Armbånd → Pi | MQTT `smartcare/{device_id}/measurement` | `ID:1;HR:72;TEMP:33.4;BAT:87` | Måling hvert 30. sekund |
| Pi → Armbånd | MQTT `smartcare/{device_id}/reminder` | `VIBRATE` | Påmindelse om medicin |
| Pi → Pilleboks | UART | `DISPENSE:{dose_id}` | Drej frem til næste planlagte rum |
| Pi → Pilleboks | UART | `DISPENSE:{dose_id}:URGENT` | Drej frem til nød-rummet |
| Pilleboks → Pi | UART | `DISPENSED:{dose_id}` / `ERROR:{dose_id}` | Kvittering / udlevering fejlede |
| Pilleboks → Pi | UART | `RFID:A1 B2 C3 D4` | Personale har scannet en brik |
| Pi → Pilleboks | UART | `ACCESS:OK` / `ACCESS:DENIED` | Svar på scanning |

## REST API

Alle kald går over HTTPS. Et token hentes med `POST /api/token` og sendes som `Authorization: Bearer <token>`. Tokens udløber efter 8 timer.

| Metode | Endpoint | Adgang | Beskrivelse |
|---|---|---|---|
| POST | `/api/token` | Alle | Login med brugernavn og adgangskode, returnerer token |
| GET | `/api/citizens` | Token | Alle borgere |
| GET | `/api/measurements?citizen=ID` | Token | Borgerens seneste målinger |
| GET | `/api/doses?citizen=ID` | Token | Dagens doser med status og udleveringstidspunkt |
| GET | `/api/alarms?citizen=ID` | Token | Doser der ikke er udleveret til tiden |
| POST | `/api/urgent/{dose_id}/approve` | Sundhedspersonale | Godkend og udlevér en akut dosis |
| POST | `/api/reminder/{citizen_id}` | Sundhedspersonale | Få armbåndet til at vibrere |
| GET | `/api/health` | Alle | Status for server og database (bruges af health check) |

Uden gyldigt token svarer API'et 401, og med forkert rolle 403.

## Sikkerhed

- **Kryptering:** MQTT og dashboard/API bruger TLS med certifikater udstedt af projektets egen CA. Armbåndet verificerer brokerens certifikat.
- **Adgang:** login med hashede adgangskoder, bearer tokens med udløb og rollestyring. Formularer på dashboardet er beskyttet mod CSRF.
- **Inputvalidering:** alle beskeder fra armbånd og pilleboks valideres med regulære udtryk og grænseværdier, før de gemmes.
- **SQL injection:** alle forespørgsler sendes som parametre (Python t-strings og psycopg).
- **Databaseregler:** en stored procedure afviser ukendte, for tidlige, dobbelte og ikke-godkendte akutte udleveringer. Appens databasebruger har kun de nødvendige rettigheder.
- **Hemmeligheder:** adgangskoder og nøgler ligger i `.env` og `config.py`, som ikke er i git.
- **Backup:** databasen krypteres med AES-256, før den uploades til Azure Blob Storage.

## Opsætning

### Server (Raspberry Pi)

1. Installér PostgreSQL og Mosquitto, og opsæt Mosquitto med TLS på port 8883.
2. Slå den serielle port til i `raspi-config` (hardware-port til, login-konsol fra).
3. Opret databaserollen `smartcare_app` og databasen, og kør skemaet:
   ```bash
   cd raspberry_pi_server
   DATABASE_URL=postgresql://postgres@localhost/smartcare python -m db.init_db
   ```
4. Opret et virtuelt miljø med Python 3.14, og installér afhængighederne:
   ```bash
   pip install -r dashboard/requirements.txt
   ```
5. Opret `raspberry_pi_server/.env` med `DATABASE_URL`, `PILLBOX_ID`, `UART_PORT`, `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD`, `MQTT_CA`, `SECRET_KEY`, `TLS_CERT` og `TLS_KEY`.
6. Start serveren, fx som systemd-tjenesten `smartcare`, og installér `scripts/smartcare.cron` i `/etc/cron.d/` for health check og backup.

Dashboardet findes derefter på `https://<pi-adresse>/`.

### Armbånd og pilleboks

Koden uploades med `mpremote` eller Thonny. Pilleboksen kræver desuden `gpio_lcd.py` og `lcd_api.py` fra [python_lcd](https://github.com/dhylands/python_lcd).

Armbåndet skal have en `config.py` (ikke i git) med `DEVICE_ID`, `WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD` og `MQTT_CA_FILE`, samt CA-certifikatet i DER-format (`ca.der`).

## Tests

Mappen `tests/` indeholder pytest-tests af API'et, valideringen af beskeder og beregningerne i ESP32-koden. De køres med:

```bash
pytest tests/
```
