-- Palier 1 : deux tables (air + météo), une ligne par ville et par heure.
-- La clé primaire (city, measured_at) empêche les doublons :
-- relancer le script pour la même journée ne crée pas de nouvelles lignes.

CREATE TABLE IF NOT EXISTS air_quality (
    city              TEXT        NOT NULL,
    measured_at       TIMESTAMPTZ NOT NULL,          -- heure de la mesure (UTC)
    pm10              REAL,                          -- µg/m³
    pm2_5             REAL,                          -- µg/m³
    nitrogen_dioxide  REAL,                          -- µg/m³ (NO2)
    fetched_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (city, measured_at)
);

CREATE TABLE IF NOT EXISTS weather (
    city              TEXT        NOT NULL,
    measured_at       TIMESTAMPTZ NOT NULL,          -- heure de la mesure (UTC)
    temperature_2m    REAL,                          -- °C
    wind_speed_10m    REAL,                          -- km/h
    wind_direction_10m REAL,                         -- degrés (0 = nord)
    precipitation     REAL,                          -- mm
    fetched_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (city, measured_at)
);

-- Journal des exécutions : chaque lancement du script y laisse une trace
-- (succès ou erreur), ce qui permet de prouver les exécutions automatiques.
CREATE TABLE IF NOT EXISTS etl_runs (
    id            SERIAL      PRIMARY KEY,
    started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ,
    run_type      TEXT        NOT NULL,              -- 'daily' ou 'backfill'
    target_start  DATE,
    target_end    DATE,
    air_rows      INTEGER,
    weather_rows  INTEGER,
    status        TEXT        NOT NULL DEFAULT 'running', -- running / success / error
    error_message TEXT,
    triggered_by  TEXT                               -- 'github-actions', 'local', ...
);
