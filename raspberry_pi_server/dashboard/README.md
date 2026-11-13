# SundhedsDashboard – Flask-demo

En enkel demo med:
- Login for Admin og Sundhedspersonale
- Dagens medicinplan og status: Udleveret, Afventer eller Planlagt
- Seneste puls- og temperaturmålinger
- Advarsler ved manglende medicinudlevering
- Responsivt layout til computer og mobil

## Start projektet

1. Installer Python 3.
2. Åbn terminal i projektmappen.
3. Opret evt. et virtuelt miljø:
   `python -m venv venv`
4. Aktivér miljøet.
5. Installer Flask:
   `pip install -r requirements.txt`
6. Start:
   `python app.py`
7. Åbn `http://127.0.0.1:5000`

## Demo-login

- Admin: `admin` / `admin123`
- Sundhedspersonale: `personale` / `personale123`

## Vigtigt før rigtig brug

Dette er kun en prototype med testdata. Login er forsimplet, data ligger i Python-kode, og der er ingen rigtig databaseforbindelse endnu. Brug ikke rigtige borger- eller helbredsoplysninger.

Til jeres projekt skal demo-data erstattes af PostgreSQL-forespørgsler. Brug sikker password-hashing, CSRF-beskyttelse, rollebaseret adgangskontrol, HTTPS, audit-log og miljøvariabler til hemmeligheder. Medicinudlevering må ikke styres alene af denne demo; status skal komme fra en valideret registrering fra pilleboksen og håndteres efter jeres sikkerhedskrav.