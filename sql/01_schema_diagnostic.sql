
 PRAGMA foreign_keys=ON;
 CREATE TABLE dim_client(client_id TEXT PRIMARY KEY,date_inscription TEXT NOT NULL);
 CREATE TABLE dim_employe(id_employe TEXT PRIMARY KEY,code_employe TEXT NOT NULL UNIQUE,date_debut TEXT NOT NULL);
 CREATE TABLE dim_produit(ean TEXT PRIMARY KEY,categorie TEXT NOT NULL,rayon TEXT NOT NULL,libelle TEXT NOT NULL,prix_centimes INTEGER NOT NULL CHECK(prix_centimes>=0));
 CREATE TABLE dim_date(date_iso TEXT PRIMARY KEY,annee INTEGER,mois INTEGER,jour INTEGER,jour_semaine INTEGER,trimestre TEXT);
 CREATE TABLE fait_vente(vente_id TEXT PRIMARY KEY,client_id TEXT NOT NULL REFERENCES dim_client(client_id),id_employe TEXT NOT NULL REFERENCES dim_employe(id_employe),ean TEXT NOT NULL REFERENCES dim_produit(ean),date_achat TEXT NOT NULL REFERENCES dim_date(date_iso),ticket_id TEXT NOT NULL,date_chargement TEXT NOT NULL);
 CREATE TABLE log_source(log_id INTEGER PRIMARY KEY,ligne_source INTEGER,id_user TEXT,date_log TEXT,action TEXT,table_cible TEXT,id_ligne TEXT,champ TEXT,detail_brut TEXT,extra_sans_entete REAL);
 CREATE INDEX ix_vente_date ON fait_vente(date_achat);
 CREATE INDEX ix_log_cible ON log_source(table_cible,action,champ,id_ligne);
 