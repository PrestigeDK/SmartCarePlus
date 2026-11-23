-- SmartCare+ database

CREATE TABLE citizen (
    citizen_id SERIAL PRIMARY KEY,
    name       TEXT NOT NULL
);

CREATE TABLE employee (
    employee_id   SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('health_staff', 'admin')),
    rfid_uid      TEXT UNIQUE
);

CREATE TABLE device (
    device_id  SERIAL PRIMARY KEY,
    citizen_id INTEGER NOT NULL REFERENCES citizen(citizen_id),
    type       TEXT NOT NULL CHECK (type IN ('wristband', 'pillbox'))
);

CREATE TABLE measurement (
    measurement_id   SERIAL PRIMARY KEY,
    device_id        INTEGER NOT NULL REFERENCES device(device_id),
    measured_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    pulse            INTEGER CHECK (pulse BETWEEN 20 AND 250),
    skin_temperature NUMERIC(4,1) CHECK (skin_temperature BETWEEN 20 AND 45),
    battery          INTEGER CHECK (battery BETWEEN 0 AND 100)
);

-- Gør det hurtigt at hente en enheds seneste målinger
CREATE INDEX ON measurement (device_id, measured_at);

CREATE TABLE dose (
    dose_id      SERIAL PRIMARY KEY,
    citizen_id   INTEGER NOT NULL REFERENCES citizen(citizen_id),
    medicine     TEXT NOT NULL,
    scheduled_at TIMESTAMPTZ NOT NULL,
    urgent       BOOLEAN NOT NULL DEFAULT false
);

-- UNIQUE sikrer at en dosis kun kan udleveres én gang
CREATE TABLE dispensing (
    dispensing_id SERIAL PRIMARY KEY,
    dose_id       INTEGER NOT NULL UNIQUE REFERENCES dose(dose_id),
    dispensed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_by   INTEGER REFERENCES employee(employee_id)
);

-- Gemmer alle scanninger, også de afviste
CREATE TABLE rfid_scan (
    scan_id     SERIAL PRIMARY KEY,
    employee_id INTEGER REFERENCES employee(employee_id),
    device_id   INTEGER NOT NULL REFERENCES device(device_id),
    uid         TEXT NOT NULL,
    scanned_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved    BOOLEAN NOT NULL
);

CREATE PROCEDURE register_dispensing(p_dose_id INTEGER, p_approved_by INTEGER DEFAULT NULL)
LANGUAGE plpgsql
AS $$
DECLARE
    v_dose dose%ROWTYPE;
BEGIN
    SELECT * INTO v_dose FROM dose WHERE dose_id = p_dose_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Dosis % findes ikke', p_dose_id;
    END IF;

    IF v_dose.scheduled_at > now() THEN
        RAISE EXCEPTION 'Dosis % er planlagt til senere', p_dose_id;
    END IF;

    IF v_dose.urgent AND NOT EXISTS (
        SELECT 1 FROM employee
        WHERE employee_id = p_approved_by AND role = 'health_staff'
    ) THEN
        RAISE EXCEPTION 'Akut medicin skal godkendes af sundhedspersonale';
    END IF;

    INSERT INTO dispensing (dose_id, approved_by) VALUES (p_dose_id, p_approved_by);
END;
$$;

-- Doser der ikke er udleveret 10 min efter tidspunktet
CREATE VIEW missed_dispensing AS
SELECT d.dose_id, d.citizen_id, d.scheduled_at
FROM dose d
LEFT JOIN dispensing x ON x.dose_id = d.dose_id
WHERE x.dose_id IS NULL
  AND NOT d.urgent
  AND d.scheduled_at < now() - INTERVAL '10 minutes';

CREATE VIEW daily_pulse AS
SELECT d.citizen_id,
       DATE(m.measured_at) AS day,
       ROUND(AVG(m.pulse)) AS avg_pulse,
       MIN(m.pulse)        AS min_pulse,
       MAX(m.pulse)        AS max_pulse
FROM measurement m
JOIN device d ON d.device_id = m.device_id
GROUP BY d.citizen_id, DATE(m.measured_at)
HAVING COUNT(*) >= 10;

-- Appen må læse alt, men kun indsætte i tre tabeller
GRANT SELECT ON ALL TABLES IN SCHEMA public TO smartcare_app;
GRANT INSERT ON measurement, rfid_scan, dispensing TO smartcare_app;
GRANT USAGE ON SEQUENCE measurement_measurement_id_seq,
                        rfid_scan_scan_id_seq,
                        dispensing_dispensing_id_seq TO smartcare_app;
GRANT EXECUTE ON PROCEDURE register_dispensing TO smartcare_app;

-- Testdata. Medarbejdere oprettes med INSERT i psql
INSERT INTO citizen (name) VALUES ('Testborger');

INSERT INTO device (citizen_id, type) VALUES (1, 'wristband'), (1, 'pillbox');

INSERT INTO dose (citizen_id, medicine, scheduled_at, urgent) VALUES
    (1, 'Medicin A', now() - INTERVAL '20 minutes', false),
    (1, 'Medicin B', now() + INTERVAL '2 hours', false),
    (1, 'Medicin C', now(), true);