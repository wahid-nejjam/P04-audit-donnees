-- R01_CA_total
SELECT date_achat,COUNT(*) lignes,SUM(p.prix_centimes)/100.0 ca_euros FROM fait_vente v JOIN dim_produit p USING(ean) GROUP BY date_achat;