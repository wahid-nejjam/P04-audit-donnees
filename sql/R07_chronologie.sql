-- R07_chronologie
SELECT date_chargement,COUNT(*) lignes,SUM(prix_centimes)/100.0 ca_euros FROM fait_vente JOIN dim_produit USING(ean) GROUP BY date_chargement;