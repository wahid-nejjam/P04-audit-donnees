-- R13_couverture_ventes_logs
WITH groupes AS (
  SELECT id_ligne, COUNT(*) AS nb_evenements,
         COUNT(DISTINCT champ) AS nb_champs,
         COUNT(DISTINCT date_log) AS nb_dates,
         MIN(date_log) AS date_log
  FROM log_source
  WHERE table_cible = 'Ventes' AND action = 'INSERT'
  GROUP BY id_ligne
 )
 SELECT (SELECT COUNT(*) FROM fait_vente) AS ventes,
        (SELECT COUNT(*) FROM groupes) AS groupes_logs,
        (SELECT COALESCE(SUM(nb_evenements),0) FROM groupes) AS evenements,
        (SELECT COUNT(*) FROM fait_vente v JOIN groupes g ON v.vente_id=g.id_ligne) AS ventes_rapprochees,
        (SELECT COUNT(*) FROM fait_vente v LEFT JOIN groupes g ON v.vente_id=g.id_ligne WHERE g.id_ligne IS NULL) AS ventes_sans_log,
        (SELECT COUNT(*) FROM groupes g LEFT JOIN fait_vente v ON v.vente_id=g.id_ligne WHERE v.vente_id IS NULL) AS groupes_sans_vente,
        (SELECT COUNT(*) FROM groupes WHERE nb_evenements<>5 OR nb_champs<>5 OR nb_dates<>1) AS groupes_non_conformes,
        (SELECT COUNT(*) FROM fait_vente v JOIN groupes g ON v.vente_id=g.id_ligne
         WHERE v.date_chargement<>g.date_log) AS dates_ingestion_en_ecart;