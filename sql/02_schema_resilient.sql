
 CREATE TABLE lot_ingestion(lot_id TEXT PRIMARY KEY,empreinte TEXT NOT NULL UNIQUE,statut TEXT NOT NULL CHECK(statut IN ('EN_COURS','VALIDE','REJETE')));
 CREATE TABLE contexte_audit(id INTEGER PRIMARY KEY CHECK(id=1),acteur TEXT NOT NULL);
 INSERT INTO contexte_audit VALUES(1,'POC_ETL');
 CREATE TABLE vente_figee(vente_id TEXT PRIMARY KEY REFERENCES fait_vente(vente_id),ean TEXT NOT NULL REFERENCES dim_produit(ean),prix_unitaire_centimes INTEGER NOT NULL CHECK(typeof(prix_unitaire_centimes)='integer' AND prix_unitaire_centimes>=0),quantite INTEGER NOT NULL CHECK(typeof(quantite)='integer' AND quantite>0),date_achat TEXT NOT NULL REFERENCES dim_date(date_iso),date_chargement TEXT NOT NULL,origine_prix TEXT NOT NULL CHECK(origine_prix IN ('ESTIME_EXTRACTION','TICKET_VALIDE')),lot_id TEXT NOT NULL REFERENCES lot_ingestion(lot_id));
 CREATE TABLE journal_audit(event_id INTEGER PRIMARY KEY,horodatage_utc TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),acteur TEXT NOT NULL,table_cible TEXT NOT NULL,cle TEXT NOT NULL,action TEXT NOT NULL,ancienne_valeur TEXT,nouvelle_valeur TEXT);
 CREATE TRIGGER trace_prix AFTER UPDATE OF prix_centimes ON dim_produit
 BEGIN INSERT INTO journal_audit(acteur,table_cible,cle,action,ancienne_valeur,nouvelle_valeur) SELECT acteur,'dim_produit',NEW.ean,'UPDATE',CAST(OLD.prix_centimes AS TEXT),CAST(NEW.prix_centimes AS TEXT) FROM contexte_audit WHERE id=1; END;
 CREATE TRIGGER trace_vente AFTER INSERT ON vente_figee
 BEGIN INSERT INTO journal_audit(acteur,table_cible,cle,action,nouvelle_valeur) SELECT acteur,'vente_figee',NEW.vente_id,'INSERT',CAST(NEW.prix_unitaire_centimes AS TEXT) FROM contexte_audit WHERE id=1; END;
 CREATE TRIGGER vente_immuable_update BEFORE UPDATE ON vente_figee BEGIN SELECT RAISE(ABORT,'Vente historisee immuable'); END;
 CREATE TRIGGER vente_immuable_delete BEFORE DELETE ON vente_figee BEGIN SELECT RAISE(ABORT,'Vente historisee immuable'); END;
 CREATE TRIGGER journal_immuable_update BEFORE UPDATE ON journal_audit BEGIN SELECT RAISE(ABORT,'Journal append-only'); END;
 CREATE TRIGGER journal_immuable_delete BEFORE DELETE ON journal_audit BEGIN SELECT RAISE(ABORT,'Journal append-only'); END;
 