-- R05_logs_tables
SELECT table_cible,action,COUNT(*) nombre FROM log_source GROUP BY table_cible,action;