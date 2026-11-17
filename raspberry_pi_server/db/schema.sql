-- SmartCare+ database

CREATE TABLE borger(
    borger_id SERIAL PRIMARY KEY,
    navn      TEXT NOT NULL
);
CREATE TABLE medarbejder (
    medarbejder_id SERIAL PRIMARY KEY,
    navn           TEXT NOT NULL,
    rolle          TEXT NOT NULL CHECK (rolle IN ('sundhedspersonale', 'admin')),
    rfid_uid       TEXT UNIQUE
);

CREATE TABLE enhed (
    enhed_id  SERIAL PRIMARY KEY,
    borger_id INTEGER NOT NULL REFERENCES borger(borger_id),
    type      TEXT NOT NULL CHECK (type IN ('armbaand', 'pilleboks'))
);

CREATE TABLE maaling (
    maaling_id      SERIAL PRIMARY KEY,
    enhed_id        INTEGER NOT NULL REFERENCES enhed(enhed_id),
    tidspunkt       TIMESTAMPTZ NOT NULL DEFAULT now(),
    puls            INTEGER CHECK (puls BETWEEN 20 AND 250),
    hudtemperatur   NUMERIC(4,1) CHECK (hudtemperatur BETWEEN 20 AND 45),
    batteri         INTEGER CHECK (batteri BETWEEN 0 AND 100)
);



CREATE TABLE dosis (
    dosis_id         SERIAL PRIMARY KEY,
    borger_id        INTEGER NOT NULL REFERENCES borger(borger_id),
    medicintidspunkt TIMESTAMPTZ NOT NULL,
    akut             BOOLEAN NOT NULL DEFAULT false
);

-- UNIQUE på dosis_id: en dosis kan kun udleveres én gang
CREATE TABLE udlevering (
    udlevering_id SERIAL PRIMARY KEY,
    dosis_id      INTEGER NOT NULL UNIQUE REFERENCES dosis(dosis_id),
    tidspunkt     TIMESTAMPTZ NOT NULL DEFAULT now(),
    godkendt_af   INTEGER REFERENCES medarbejder(medarbejder_id)
);

-- Alle adgangsforsøg på pilleboksen, også afviste
CREATE TABLE rfid_scanning (
    scanning_id    SERIAL PRIMARY KEY,
    medarbejder_id INTEGER REFERENCES medarbejder(medarbejder_id),
    enhed_id       INTEGER NOT NULL REFERENCES enhed(enhed_id),
    uid            TEXT NOT NULL,
    tidspunkt      TIMESTAMPTZ NOT NULL DEFAULT now(),
    godkendt       BOOLEAN NOT NULL
);

-- ---------- Stored procedure ----------

CREATE PROCEDURE registrer_udlevering(p_dosis_id INTEGER, p_godkendt_af INTEGER DEFAULT NULL)
LANGUAGE plpgsql
AS $$
DECLARE
    v_dosis dosis%ROWTYPE;
BEGIN
    SELECT * INTO v_dosis FROM dosis WHERE dosis_id = p_dosis_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Dosis % findes ikke i medicinplanen', p_dosis_id;
    END IF;

    IF v_dosis.medicintidspunkt > now() THEN
        RAISE EXCEPTION 'Dosis % er planlagt til senere', p_dosis_id;
    END IF;

    IF v_dosis.akut AND NOT EXISTS (
        SELECT 1 FROM medarbejder
        WHERE medarbejder_id = p_godkendt_af AND rolle = 'sundhedspersonale'
    ) THEN
        RAISE EXCEPTION 'Akut medicin skal godkendes af sundhedspersonale';
    END IF;

    -- Er dosis allerede udleveret, afviser UNIQUE-begrænsningen indsættelsen
    INSERT INTO udlevering (dosis_id, godkendt_af) VALUES (p_dosis_id, p_godkendt_af);
END;
$$;

-- ---------- Views ----------

-- Planlagte doser, der ikke er udleveret 10 minutter efter tidspunktet
CREATE VIEW manglende_udlevering AS
SELECT d.dosis_id, d.borger_id, d.medicintidspunkt
FROM dosis d
LEFT JOIN udlevering u ON u.dosis_id = d.dosis_id
WHERE u.dosis_id IS NULL
  AND NOT d.akut
  AND d.medicintidspunkt < now() - INTERVAL '10 minutes';

-- Daglig puls pr. borger. HAVING fjerner dage med for få målinger.
CREATE VIEW daglig_puls AS
SELECT e.borger_id,
       DATE(m.tidspunkt)   AS dag,
       ROUND(AVG(m.puls))  AS gns_puls,
       MIN(m.puls)         AS min_puls,
       MAX(m.puls)         AS max_puls
FROM maaling m
JOIN enhed e ON e.enhed_id = m.enhed_id
GROUP BY e.borger_id, DATE(m.tidspunkt)
HAVING COUNT(*) >= 10;

-- ---------- Rettigheder ----------

GRANT SELECT ON ALL TABLES IN SCHEMA public TO smartcare_app;
GRANT INSERT ON maaling, rfid_scanning, udlevering TO smartcare_app;
GRANT USAGE ON SEQUENCE maaling_maaling_id_seq,
                        rfid_scanning_scanning_id_seq,
                        udlevering_udlevering_id_seq TO smartcare_app;
GRANT EXECUTE ON PROCEDURE registrer_udlevering TO smartcare_app;

-- ---------- testdata (fjernes før rigtig drift) ----------

INSERT INTO borger (navn) VALUES ('Testborger 1');

INSERT INTO medarbejder (navn, rolle, rfid_uid) VALUES
    ('Test Sygeplejerske', 'sundhedspersonale', 'A3 4F 12 9C'),
    ('Test Admin', 'admin', NULL);

INSERT INTO enhed (borger_id, type) VALUES
    (1, 'armbaand'),
    (1, 'pilleboks');

INSERT INTO dosis (borger_id, medicintidspunkt, akut) VALUES
    (1, now() - INTERVAL '20 minutes', false),
    (1, now() + INTERVAL '2 hours', false),
    (1, now(), true);

INSERT INTO maaling (enhed_id, puls, hudtemperatur, batteri) VALUES
    (1, 72, 33.4, 90),
    (1, 75, 33.6, 89);