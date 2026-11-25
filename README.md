# Retningslinjer for udvikling af SmartCare+

Dette dokument beskriver den fælles mappestruktur, kodestandard og Git-workflow for projektet.

## 1. Mappestruktur

Projektet er opdelt efter hardware-enheder og server-infrastruktur for at isolere ansvarsområder og gøre test nemmere.

```text
SmartCare-Plus/
│
├── docs/                         # Dokumentation, diagrammer, referater og bilag
│
├── esp32_armbaand/               # Kode til armbånd (Klient)
│   ├── main.py                   # Entry point: måler, sender og lytter efter påmindelser
│   ├── config_example.py         # Kopiéres til config.py (WiFi/MQTT-login, ignoreres af git)
│   ├── sensors/
│   │   ├── lmt84.py              # Aflæsning af hudtemperatur
│   │   ├── pulsesensor.py        # Aflæsning og beregning af puls
│   │   └── lipo_battery.py       # ADC aflæsning af 3.7v batteriniveau
│   ├── actuators/
│   │   └── vibration_motor.py    # Styring af FIT0774 vibrationsmotor
│   └── communication/
│       ├── wifi_connection.py    # Forbindelse til WiFi
│       └── mqtt_connection.py    # MQTT over TLS: målinger ud, påmindelser ind
│
├── esp32_pilleboks/              # Kode til pilleboks (Klient på Educaboard)
│   ├── main.py                   # Entry point der styrer logik for udlevering
│   ├── components/
│   │   ├── stepper_motor.py      # Styring af 28BYJ-48 via ULN2003
│   │   ├── carousel.py           # 4 rum á 90°: nød-rum + 3 planlagte, husker position
│   │   ├── rfid_rc522.py         # Aflæsning af UID fra RFID-brikker (RC522)
│   │   └── lcd_display.py        # Educaboardets 20x4 LCD (kræver gpio_lcd.py + lcd_api.py)
│   └── communication/
│       └── uart_connection.py    # Linjebaseret UART til Raspberry Pi
│
├── raspberry_pi_server/          # Python backend og server-infrastruktur
│   ├── api/                      # REST API endpoints
│   ├── mqtt/                     # MQTT broker/subscriber logik
│   ├── db/                       # PostgreSQL databaseforbindelse og regex validering
│   │   ├── schema.sql            # Ren SQL der definerer tabeller, primary keys og foreign keys
│   │   ├── init_db.py            # Python-script der kører schema.sql og opretter tabellerne
│   │   ├── connection.py         # Henter login fra .env og opretter forbindelse til PostgreSQL
│   │   └── repository.py         # Python-funktioner med regex-validering og INSERT/SELECT queries
│   ├── dashboard/                # HTTPS web-dashboard filer
│   ├── scripts/                  # Bash-scripts til drift, backup og overvågning
│   │   ├── backup_smartcare.sh   # Daglig krypteret backup til Azure Blob Storage
│   │   └── health_check.sh       # Self-healing og tjek af services/UART
│   └── .env                      # MILJØVARIABLER (Må ALDRIG committes)
│
├── tests/                        # Fælles test-mappe til pytest
│   ├── test_api.py
│   ├── test_db_regex.py
│   └── test_hardware_logic.py
│
├── .gitignore                    # Filer der ikke skal på GitHub
├── requirements.txt              # Python afhængigheder
└── README.md                     # Projektbeskrivelse og setup-guide
```

## 2. Kommunikationsprotokol

Alle beskeder er ASCII-tekst. UART sender én besked pr. linje (`\n`, 115200 baud).

| Fra → Til | Kanal | Besked | Betydning |
|---|---|---|---|
| Armbånd → Pi | MQTT `smartcare/{device_id}/measurement` | `ID:1;HR:72;TEMP:33.4;BAT:87` | Måling hvert 30. sekund |
| Pi → Armbånd | MQTT `smartcare/{device_id}/reminder` | `VIBRATE` | Påmindelse om medicin |
| Pi → Pilleboks | UART | `DISPENSE:{dose_id}` | Udlevér planlagt dosis: drej frem til næste planlagte rum (databasen har godkendt) |
| Pi → Pilleboks | UART | `DISPENSE:{dose_id}:URGENT` | Udlevér akut dosis: drej frem til nød-rummet (godkendt af sundhedspersonale) |
| Pilleboks → Pi | UART | `DISPENSED:{dose_id}` / `ERROR:{dose_id}` | Kvittering / udlevering fejlede |
| Pilleboks → Pi | UART | `RFID:A1 B2 C3 D4` | Personale har scannet en brik |
| Pi → Pilleboks | UART | `ACCESS:OK` / `ACCESS:DENIED` | Svar på scanning. Ved OK udleveres en ventende akut dosis |

## 3. Kodestandard

Al kode der skrives til projektet skal overholde følgende principper (Dog mest fokus på funktionalitet, sikkerhed og robusthed):

* **Functionality:** Koden skal testes lokalt og virke efter hensigten, før der laves et commit.

* **Readability:** Anvend beskrivende, engelske variabel- og funktionsnavne (f.eks. `temperature_sensor` frem for `t`).

* **Documentation:** Brug docstrings i toppen af alle funktioner og klasser til at forklare formål, parametre og returværdier.

* **Standards Compliance:** Koden skal overholde PEP 8. Brug en auto-formatter (f.eks. ruff, Black eller autopep8) i Visual Studio Code.

* **Reusability:** Skriv hardware-logik og funktioner generisk, så de kan genbruges på tværs af systemet uden at være hårdkodet til specifikke scenarier.

* **Maintainability:** Følg "Single Responsibility"-princippet. En funktion skal kun udføre én logisk opgave.

* **Robustness:** Pak netværks- og hardware-kald ind i `try-except` blokke. Håndtér uventede fejl og implementér reconnect-logik (f.eks. ved mistet MQTT-forbindelse).

* **Testability:** Funktioner skal returnere data i stedet for at benytte `print()`, så de nemt kan verificeres af `pytest`.

* **Efficiency:** Anvend `threading` (som ved UART-kommunikationen) for at forhindre blokerende kode på hardwaren.

* **Scalability:** Databasen og backend-logikken skal designes til at kunne håndtere data fra flere brugere/enheder samtidigt.

* **Security:**

  * Valider alt indgående data med regulære udtryk (regex) før databaselagring for at forhindre SQL-injections.

  * API-kald skal sikres med Bearer tokens over HTTPS.

  * Følsomme oplysninger (database-passwords, API-nøgler) skal placeres i `.env` filen, som er tilføjet til `.gitignore`.

## 4. Git Workflow og Guide til Visual Studio Code

Projektet benytter tre niveauer af branches:

* `main`: Kun testet og godkendt kode klar til produktion/aflevering.

* `test`: Staging-miljø. Her samles features til fælles integrationstest.

* `feature/*` eller `bugfix/*`: Arbejdsgrene til nyudvikling.

**Der committes aldrig direkte til `main` eller `test`.**

### Arbejdsgang for nye features

**Trin 1: Opret en ny branch**

1. Skift til `test`-branchen i VS Code terminalen og hent seneste opdateringer:
   `git checkout test` efterfulgt af `git pull`.

2. Klik på branch-navnet (`test`) nederst i venstre hjørne af VS Code.

3. Vælg **Create new branch** i dropdown-menuen i toppen.

4. Navngiv branchen (f.eks. `feature/rfid-scanner` eller `setup/db-connection`) og tryk Enter.

**Trin 2: Skriv og Commit kode**

1. Udfør arbejdet og gem filerne lokalt.

2. Åbn **Source Control** (Ctrl+Shift+G) i venstre sidemenu.

3. Tryk på **+ (Stage Changes)** ud for de filer, der skal med i committet.

4. Skriv en beskrivende commit-besked i tekstfeltet (f.eks. "Implementeret regex til pulsvalidering").

5. Tryk på **Commit**.

**Trin 3: Push til GitHub**

1. Tryk på **Publish Branch** (eller **Sync Changes**) i Source Control menuen for at sende branchen til GitHub.

**Trin 4: Merge til Test (Code Review)**

1. Åbn repositoryet på GitHub i en browser.

2. Klik på **Compare & pull request** ud for din netop pushed branch.

3. Sæt *base* til `test` og *compare* til din feature-branch.

4. Tilføj en kort beskrivelse af ændringerne og tryk **Create pull request**.

5. Få et andet gruppemedlem til at gennemse koden. Hvis den er godkendt, trykkes der **Merge pull request**.

**Trin 5: Merge til Main (Før aflevering)**
Når alle funktioner på `test`-branchen er færdigudviklede og har bestået systemtest (inkl. netværk og databaselogik):

1. Opret en ny Pull Request på GitHub med *base* sat til `main` og *compare* sat til `test`.

2. Merge pull requesten. Kodebasen på `main` er nu opdateret og klar.
