-- R08_logs_sensibles
SELECT log_id,date_log,action,table_cible,id_ligne,champ FROM log_source WHERE action IN ('UPDATE','DELETE');