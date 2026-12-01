-- Palier 2 : vue journalière (une ligne = un jour à Marseille, heure locale).
-- Les mesures sont stockées en UTC ; on les regroupe par jour en Europe/Paris.
-- On ne garde que les jours complets (>= 20 heures de mesures sur 24).

CREATE OR REPLACE VIEW daily_marseille AS
WITH air AS (
    SELECT (measured_at AT TIME ZONE 'Europe/Paris')::date AS jour,
           AVG(pm10)             AS pm10,
           MAX(pm10)             AS pm10_max_horaire,
           AVG(pm2_5)            AS pm2_5,
           AVG(nitrogen_dioxide) AS no2,
           COUNT(*)              AS heures_air
    FROM air_quality
    WHERE city = 'Marseille'
    GROUP BY 1
),
meteo AS (
    SELECT (measured_at AT TIME ZONE 'Europe/Paris')::date AS jour,
           AVG(wind_speed_10m)   AS vent,
           MAX(wind_speed_10m)   AS vent_max,
           -- direction moyenne : moyenne vectorielle (sinon 350° et 10° donneraient 180°)
           (DEGREES(ATAN2(AVG(SIN(RADIANS(wind_direction_10m))),
                          AVG(COS(RADIANS(wind_direction_10m))))) + 360)::numeric % 360
                                 AS direction_vent,
           -- heures de mistral : vent de secteur nord-ouest à nord (290°-360°) et >= 25 km/h
           COUNT(*) FILTER (WHERE wind_direction_10m >= 290
                              AND wind_speed_10m >= 25) AS heures_mistral,
           AVG(temperature_2m)   AS temperature,
           SUM(precipitation)    AS precipitations,
           COUNT(*)              AS heures_meteo
    FROM weather
    WHERE city = 'Marseille'
    GROUP BY 1
)
SELECT air.jour,
       air.pm10, air.pm10_max_horaire, air.pm2_5, air.no2,
       meteo.vent, meteo.vent_max, meteo.direction_vent, meteo.heures_mistral,
       meteo.temperature, meteo.precipitations
FROM air
JOIN meteo USING (jour)
WHERE air.heures_air >= 20 AND meteo.heures_meteo >= 20;
