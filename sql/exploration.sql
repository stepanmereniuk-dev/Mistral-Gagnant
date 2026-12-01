-- =====================================================================
-- Palier 2 — Exploration SQL : le mistral fait-il baisser la pollution ?
-- Prérequis : sql/views.sql (vue daily_marseille, une ligne par jour).
-- Seuil de pic retenu : 30 µg/m³ (voir requête 2 : aucun jour > 50).
-- =====================================================================


-- 1) PM10 moyen par jour
--    Moyenne des 24 mesures horaires de chaque journée (heure de Paris).
SELECT jour,
       ROUND(pm10::numeric, 1)             AS pm10_moyen,
       ROUND(pm10_max_horaire::numeric, 1) AS pm10_max_horaire
FROM daily_marseille
ORDER BY jour;


-- 2) Nombre de jours de pic
--    Seuil officiel d'information : 50 µg/m³ en moyenne journalière.
--    Sur nos données (modèle CAMS via Open-Meteo) il n'y en a aucun,
--    on compte donc aussi avec des seuils plus bas pour situer la distribution.
SELECT COUNT(*)                               AS jours_total,
       COUNT(*) FILTER (WHERE pm10 > 50)      AS jours_pic_50,
       COUNT(*) FILTER (WHERE pm10 > 30)      AS jours_pic_30,
       COUNT(*) FILTER (WHERE pm10 > 20)      AS jours_sup_20,
       ROUND(MAX(pm10)::numeric, 1)           AS pm10_journalier_max,
       ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY pm10)::numeric, 1)
                                              AS pm10_percentile_90
FROM daily_marseille;


-- 3) Les jours de pic (> 30 µg/m³) : quand et avec quelle météo ?
SELECT jour,
       ROUND(pm10::numeric, 1)        AS pm10,
       ROUND(vent::numeric, 1)        AS vent_kmh,
       heures_mistral,
       ROUND(temperature::numeric, 1) AS temperature,
       ROUND(precipitations::numeric, 1) AS pluie_mm
FROM daily_marseille
WHERE pm10 > 30
ORDER BY jour;


-- 4) PM10 moyen les jours de vent fort contre les jours de vent faible
--    Vent fort = vent moyen de la journée >= 20 km/h.
SELECT CASE WHEN vent >= 20 THEN 'vent fort (>= 20 km/h)'
            ELSE 'vent faible (< 20 km/h)' END AS type_jour,
       COUNT(*)                              AS nb_jours,
       ROUND(AVG(pm10)::numeric, 1)          AS pm10_moyen,
       ROUND(AVG(pm2_5)::numeric, 1)         AS pm2_5_moyen,
       ROUND(AVG(no2)::numeric, 1)           AS no2_moyen
FROM daily_marseille
GROUP BY 1
ORDER BY pm10_moyen DESC;


-- 5) Le mistral précisément : vent de nord-ouest à nord (290°-360°) et >= 25 km/h.
--    Jour de mistral = au moins 6 heures de mistral dans la journée.
SELECT CASE WHEN heures_mistral >= 6 THEN 'jour de mistral'
            ELSE 'sans mistral' END   AS type_jour,
       COUNT(*)                       AS nb_jours,
       ROUND(AVG(vent)::numeric, 1)   AS vent_moyen,
       ROUND(AVG(pm10)::numeric, 1)   AS pm10_moyen,
       ROUND(AVG(no2)::numeric, 1)    AS no2_moyen
FROM daily_marseille
GROUP BY 1;


-- 6) PM10 selon la force du vent (tranches de 10 km/h) :
--    la baisse est-elle progressive ?
SELECT (FLOOR(vent / 10) * 10)::int || '-' || (FLOOR(vent / 10) * 10 + 10)::int || ' km/h'
                                     AS tranche_vent,
       COUNT(*)                      AS nb_jours,
       ROUND(AVG(pm10)::numeric, 1)  AS pm10_moyen
FROM daily_marseille
GROUP BY FLOOR(vent / 10)
ORDER BY FLOOR(vent / 10);


-- 7) Effet le lendemain : après un jour de mistral, l'air reste-t-il plus propre ?
--    LAG / LEAD permettent de comparer un jour à la veille / au lendemain.
WITH j AS (
    SELECT jour, pm10, heures_mistral,
           LEAD(pm10) OVER (ORDER BY jour) AS pm10_lendemain
    FROM daily_marseille
)
SELECT CASE WHEN heures_mistral >= 6 THEN 'jour de mistral'
            ELSE 'sans mistral' END        AS type_jour,
       ROUND(AVG(pm10)::numeric, 1)           AS pm10_jour,
       ROUND(AVG(pm10_lendemain)::numeric, 1) AS pm10_lendemain
FROM j
GROUP BY 1;


-- 8) Corrélations : quel facteur météo est le plus lié au PM10 ?
--    (-1 = fait baisser, 0 = aucun lien, +1 = fait monter)
SELECT ROUND(CORR(pm10, vent)::numeric, 2)           AS corr_vent,
       ROUND(CORR(pm10, temperature)::numeric, 2)    AS corr_temperature,
       ROUND(CORR(pm10, precipitations)::numeric, 2) AS corr_pluie,
       ROUND(CORR(pm10, heures_mistral)::numeric, 2) AS corr_heures_mistral
FROM daily_marseille;


-- 9) Saisonnalité : PM10 et vent par mois
SELECT TO_CHAR(DATE_TRUNC('month', jour), 'YYYY-MM') AS mois,
       ROUND(AVG(pm10)::numeric, 1)                 AS pm10_moyen,
       ROUND(AVG(vent)::numeric, 1)                 AS vent_moyen,
       COUNT(*) FILTER (WHERE heures_mistral >= 6)  AS jours_mistral
FROM daily_marseille
GROUP BY 1
ORDER BY 1;
