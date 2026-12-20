-- R11_retard
SELECT vente_id,date_achat,date_chargement FROM fait_vente WHERE date_chargement>date_achat;