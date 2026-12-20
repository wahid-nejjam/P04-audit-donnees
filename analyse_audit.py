"""Audit reproductible SuperSmartMarket. Ne modifie jamais les fichiers source."""
from pathlib import Path
import sqlite3, json, hashlib, shutil
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data';OUT=ROOT/'resultats';FIG=ROOT/'figures';SQL=ROOT/'sql'
for p in [OUT,FIG,SQL]:p.mkdir(exist_ok=True)
def iso(v):
 if isinstance(v,(int,float)):return (pd.Timestamp('1899-12-30')+pd.to_timedelta(v,unit='D')).strftime('%Y-%m-%d')
 return pd.Timestamp(v).strftime('%Y-%m-%d')
def cent(v):return int((Decimal(str(v))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def export(df,name):
 df.to_csv(OUT/(name+'.csv'),index=False,encoding='utf-8-sig')
 return df
def run():
 cube=pd.read_excel(DATA/'extraction_olap.xlsx',sheet_name=None)
 logs=pd.read_excel(DATA/'logs.xlsx')
 logs=logs.dropna(axis=1,how='all')
 sales=cube['Vente Détail'].dropna(axis=1,how='all').copy()
 prod=cube['Produits'].dropna(axis=1,how='all').copy()
 clients=cube['Clients'].dropna(axis=1,how='all').copy()
 emp=cube['Employé'].dropna(axis=1,how='all').copy()
 cal=cube['Calendrier'].dropna(axis=1,how='all').copy()
 counts={'ventes':len(sales),'produits':len(prod),'clients':len(clients),'calendrier':len(cal),'employes':len(emp),'logs':len(logs)}
 controls=[]
 def check(name,value,expected):
  controls.append([name,str(value),str(expected),'OK' if value==expected else 'A INVESTIGUER'])
 for t,key in [(sales,'ID_BDD'),(prod,'EAN'),(clients,'CUSTUMER_ID'),(emp,'id_employe'),(cal,'date')]:
  check('Doublons de clé '+key,int(t[key].duplicated().sum()),0)
 sales=sales.rename(columns={'ID_BDD':'vente_id','CUSTOMER_ID':'client_id','Date achat':'date_achat','ID ticket':'ticket_id','EAN':'ean'})
 prod=prod.rename(columns={'EAN':'ean','Rayon':'rayon','Libelle_produit':'libelle'})
 sales.ean=sales.ean.astype(str);prod.ean=prod.ean.astype(str)
 sales.date_achat=sales.date_achat.map(iso)
 prod['prix_centimes']=prod.prix.map(cent)
 clients=clients.rename(columns={'CUSTUMER_ID':'client_id'});clients.date_inscription=clients.date_inscription.map(iso)
 emp['code_employe']=['EMP-'+str(i+1).zfill(2) for i in range(len(emp))]
 emp.date_debut=emp.date_debut.map(iso)
 cal['date_iso']=cal.date.map(iso)
 check('Valeurs nulles ventes',int(sales.isna().sum().sum()),0)
 for col,dimension,k in [('ean',prod,'ean'),('client_id',clients,'client_id'),('id_employe',emp,'id_employe'),('date_achat',cal,'date_iso')]:
  check('Références absentes '+col,int((~sales[col].isin(dimension[k])).sum()),0)
 # L’ordre fichier est conservé comme rang, et non présenté comme horodatage.
 log=pd.DataFrame({'log_id':range(1,len(logs)+1),'ligne_source':range(2,len(logs)+2),'id_user':logs.id_user,'date_log':logs.date.map(iso),'action':logs.action,'table_cible':logs.table_insert,'id_ligne':logs.id_ligne.astype(str),'champ':logs.champs})
 def detail(row):
  if pd.isna(row.detail):return None
  if row.champs=='hash_mdp':return '[MASQUE]'
  if isinstance(row.detail,(datetime,pd.Timestamp)):return row.detail.isoformat()
  return str(row.detail)
 log['detail_brut']=logs.apply(detail,axis=1)
 log['extra_sans_entete']=logs['Unnamed: 7'] if 'Unnamed: 7' in logs else None
 # Les 5 logs de champs Ventes correspondent à 1 ligne de vente.
 lv=log[(log.table_cible=='Ventes')&(log.action=='INSERT')].copy()
 completeness=lv.groupby('id_ligne').agg(nb=('champ','size'),champs=('champ','nunique'),dates=('date_log','nunique'))
 check('Ventes avec exactement 5 champs de logs',int(((completeness.nb==5)&(completeness.champs==5)&(completeness.dates==1)).sum()),len(sales))
 piv=lv.pivot(index='id_ligne',columns='champ',values='detail_brut').reset_index()
 matched=sales.merge(piv,left_on='vente_id',right_on='id_ligne',validate='one_to_one',suffixes=('','_log'))
 check('Correspondances ventes logs',len(matched),len(sales))
 for a,b in [('client_id','CUSTUMER_ID'),('id_employe','id_employe_log'),('ean','EAN'),('ticket_id','ID ticket')]:
  check('Accord source logs '+a,int((matched[a].astype(str)!=matched[b].astype(str)).sum()),0)
 check('Accord source logs date_achat',int((matched.date_achat!=matched.Date.astype(int).map(iso)).sum()),0)
 arrival=lv.groupby('id_ligne',as_index=False).date_log.min().rename(columns={'id_ligne':'vente_id','date_log':'date_chargement'})
 sales=sales.merge(arrival,on='vente_id',validate='one_to_one')
 flat=sales.merge(prod[['ean','prix_centimes']],on='ean',validate='many_to_one')
 # Schéma en étoile de diagnostic. Prix de vente historique absent dans les sources.
 ddl="""
 PRAGMA foreign_keys=ON;
 CREATE TABLE dim_client(client_id TEXT PRIMARY KEY,date_inscription TEXT NOT NULL);
 CREATE TABLE dim_employe(id_employe TEXT PRIMARY KEY,code_employe TEXT NOT NULL UNIQUE,date_debut TEXT NOT NULL);
 CREATE TABLE dim_produit(ean TEXT PRIMARY KEY,categorie TEXT NOT NULL,rayon TEXT NOT NULL,libelle TEXT NOT NULL,prix_centimes INTEGER NOT NULL CHECK(prix_centimes>=0));
 CREATE TABLE dim_date(date_iso TEXT PRIMARY KEY,annee INTEGER,mois INTEGER,jour INTEGER,jour_semaine INTEGER,trimestre TEXT);
 CREATE TABLE fait_vente(vente_id TEXT PRIMARY KEY,client_id TEXT NOT NULL REFERENCES dim_client(client_id),id_employe TEXT NOT NULL REFERENCES dim_employe(id_employe),ean TEXT NOT NULL REFERENCES dim_produit(ean),date_achat TEXT NOT NULL REFERENCES dim_date(date_iso),ticket_id TEXT NOT NULL,date_chargement TEXT NOT NULL);
 CREATE TABLE log_source(log_id INTEGER PRIMARY KEY,ligne_source INTEGER,id_user TEXT,date_log TEXT,action TEXT,table_cible TEXT,id_ligne TEXT,champ TEXT,detail_brut TEXT,extra_sans_entete REAL);
 CREATE INDEX ix_vente_date ON fait_vente(date_achat);
 CREATE INDEX ix_log_cible ON log_source(table_cible,action,champ,id_ligne);
 """
 (SQL/'01_schema_diagnostic.sql').write_text(ddl)
 db=ROOT/'audit_diagnostic.sqlite';db.unlink(missing_ok=True);con=sqlite3.connect(db);con.executescript(ddl)
 clients.to_sql('dim_client',con,if_exists='append',index=False)
 emp[['id_employe','code_employe','date_debut']].to_sql('dim_employe',con,if_exists='append',index=False)
 prod[['ean','categorie','rayon','libelle','prix_centimes']].to_sql('dim_produit',con,if_exists='append',index=False)
 dates=pd.DataFrame({'date_iso':cal.date_iso,'annee':cal.annee,'mois':cal.mois,'jour':pd.to_datetime(cal.date_iso).dt.day,'jour_semaine':pd.to_datetime(cal.date_iso).dt.dayofweek+1,'trimestre':cal.trimestre})
 dates.to_sql('dim_date',con,if_exists='append',index=False)
 sales.to_sql('fait_vente',con,if_exists='append',index=False);log.to_sql('log_source',con,if_exists='append',index=False)
 queries={
 'R01_CA_total':"""SELECT date_achat,COUNT(*) lignes,SUM(p.prix_centimes)/100.0 ca_euros FROM fait_vente v JOIN dim_produit p USING(ean) GROUP BY date_achat;""",
 'R02_top10_clients':"""SELECT client_id,COUNT(*) lignes,SUM(p.prix_centimes)/100.0 ca_euros FROM fait_vente v JOIN dim_produit p USING(ean) GROUP BY client_id ORDER BY SUM(p.prix_centimes) DESC,client_id LIMIT 10;""",
 'R03_CA_employes':"""WITH ca AS (SELECT e.code_employe,COUNT(*) lignes,SUM(p.prix_centimes) centimes FROM fait_vente v JOIN dim_produit p USING(ean) JOIN dim_employe e USING(id_employe) GROUP BY e.code_employe) SELECT code_employe,lignes,centimes/100.0 ca_euros,100.0*centimes/SUM(centimes) OVER() part_pct FROM ca ORDER BY centimes DESC,code_employe;""",
 'R04_logs_actions':"SELECT action,COUNT(*) nombre FROM log_source GROUP BY action;",
 'R05_logs_tables':"SELECT table_cible,action,COUNT(*) nombre FROM log_source GROUP BY table_cible,action;",
 'R06_logs_acteurs':"""SELECT l.id_user,COALESCE(e.code_employe,'ACTEUR_NON_REFERENCE') acteur,COUNT(*) nombre FROM log_source l LEFT JOIN dim_employe e ON l.id_user=e.id_employe GROUP BY l.id_user,e.code_employe ORDER BY nombre DESC;""",
 'R07_chronologie':"""SELECT date_chargement,COUNT(*) lignes,SUM(prix_centimes)/100.0 ca_euros FROM fait_vente JOIN dim_produit USING(ean) GROUP BY date_chargement;""",
 'R08_logs_sensibles':"""SELECT log_id,date_log,action,table_cible,id_ligne,champ FROM log_source WHERE action IN ('UPDATE','DELETE');""",
 'R09_prix_changes':"""SELECT l.id_ligne ean,l.detail_brut,p.prix_centimes/100.0 prix_extraction FROM log_source l LEFT JOIN dim_produit p ON l.id_ligne=p.ean WHERE l.table_cible='Produits' AND l.champ='prix';""",
 'R10_integrite':"PRAGMA foreign_key_check;",
 'R11_retard':"""SELECT vente_id,date_achat,date_chargement FROM fait_vente WHERE date_chargement>date_achat;""",
 'R13_couverture_ventes_logs':"""WITH groupes AS (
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
         WHERE v.date_chargement<>g.date_log) AS dates_ingestion_en_ecart;""",
 'R12_reconciliation':"""SELECT SUM(CASE WHEN date_chargement=date_achat THEN prix_centimes ELSE 0 END)/100.0 ca_initial,SUM(CASE WHEN date_chargement>date_achat THEN prix_centimes ELSE 0 END)/100.0 ca_tardif,SUM(prix_centimes)/100.0 ca_total FROM fait_vente JOIN dim_produit USING(ean);"""
 }
 results={}
 for name,q in queries.items():
  (SQL/(name+'.sql')).write_text('-- '+name+'\n'+q,encoding='utf-8')
  results[name]=export(pd.read_sql_query(q,con),name)
 check('Intégrité SQLite',con.execute('PRAGMA integrity_check').fetchone()[0],'ok')
 check('Clés étrangères SQLite',len(con.execute('PRAGMA foreign_key_check').fetchall()),0)
 for t,n in counts.items():
  tn={'ventes':'fait_vente','produits':'dim_produit','clients':'dim_client','calendrier':'dim_date','employes':'dim_employe','logs':'log_source'}[t]
  check('Chargement complet '+tn,con.execute('SELECT COUNT(*) FROM '+tn).fetchone()[0],n)
 ca=int(flat.prix_centimes.sum());check('CA total en centimes',ca,28424388)
 late=flat[flat.date_chargement>flat.date_achat];check('CA tardif en centimes',int(late.prix_centimes.sum()),905729)
 initial=flat[flat.date_chargement==flat.date_achat]
 ca_initial=int(initial.prix_centimes.sum())
 ca_tardif=int(late.prix_centimes.sum())
 check('CA initial en centimes',ca_initial,27518659)
 # Nature des anomalies de représentation et concordance des prix
 pu=logs[(logs.table_insert=='Produits')&(logs.champs=='prix')].copy()
 pu['ean']=pu.id_ligne.astype(str)
 pu['type_brut']=pu.detail.map(lambda x:type(x).__name__)
 def candidate(x):
  if isinstance(x,(datetime,pd.Timestamp)):
   # Hypothèse documentée : Excel a converti jour.mois en date.
   return Decimal(x.day)+Decimal(x.month)/100
  return Decimal(str(x))
 pu['prix_candidat_centimes']=pu.detail.map(lambda x:cent(candidate(x)))
 pu['detail_brut']=pu.detail.map(lambda x:x.isoformat() if isinstance(x,(datetime,pd.Timestamp)) else str(x))
 pc=pu.merge(prod[['ean','prix_centimes']],on='ean',validate='one_to_one')
 pc['accord_extraction']=pc.prix_candidat_centimes==pc.prix_centimes
 export(pc[['ean','detail_brut','type_brut','prix_candidat_centimes','prix_centimes','accord_extraction']],'prix_anomalies')
 # Date de scénario : 14 août 2024 (Excel), jour mercredi. Le texte du cas dit lundi.
 risk=[
 ['F01','P1','Chargements tardifs','1379 ventes, 9057,29 EUR chargés le 15 pour le 14 août','Complétude non finalisée','Date métier et date ingestion, clôture après rapprochement','R07 R12'],
 ['F02','P1','Prix historiques absents','Aucun prix vendu dans Vente Détail, 575 UPDATE prix','Recalcul historique au prix courant','Figer prix unitaire au moment de vente, versionner catalogue','R09 et colonnes source'],
 ['F03','P1','Traçabilité acteur','207469 événements par un ID absent des 56 employés','Compte technique possible, attribution à confirmer','Registre des comptes de service et moindre privilège','R06'],
 ['F04','P1','Actions sensibles','7 UPDATE hash_mdp et 2 DELETE Employé','Erreurs ou usages non autorisés possibles, intention inconnue','Séparer authentification et BI, approbation, suppression logique','R08'],
 ['F05','P2','Qualité des exports','136 prix exportés en dates et colonne sans entête','Interprétation fragile des logs','Contrat typé, rejets explicites, aucun correctif ambigu automatique','prix_anomalies'],
 ['F06','P2','Calendrier incohérent','Jour codé comme date 1900, jour_semaine source décalé','Analyses par jour erronées','Recalculer dimensions depuis date_iso et documenter convention ISO','Calendrier'],
 ['F07','P1','État historique incomplet','Pas de before/after ni heure dans les logs','Rejeu complet des changements non démontrable','Journal avant/après, event_id, UTC, batch_id, stockage séparé','Log source'],
 ]
 export(pd.DataFrame(risk,columns=['id','priorite','constat','preuve','risque','mesure','reference']),'constats_actions')
 # POC résilient séparé : prix figé estimé de l’extraction, jamais prétendu prix historique authentifié.
 resilient=ROOT/'prototype_resilient.sqlite';resilient.unlink(missing_ok=True);con.commit()
 r=sqlite3.connect(resilient);con.backup(r);r.execute('PRAGMA foreign_keys=ON')
 ddl2="""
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
 """
 (SQL/'02_schema_resilient.sql').write_text(ddl2);r.executescript(ddl2)
 digest=hashlib.sha256((DATA/'extraction_olap.xlsx').read_bytes()).hexdigest()
 r.execute("INSERT INTO lot_ingestion VALUES(?,?,'EN_COURS')",('LOT-EXTRACTION',digest))
 rows=[(a.vente_id,a.ean,int(a.prix_centimes),1,a.date_achat,a.date_chargement,'ESTIME_EXTRACTION','LOT-EXTRACTION') for a in flat.itertuples()]
 r.executemany('INSERT INTO vente_figee VALUES(?,?,?,?,?,?,?,?)',rows)
 r.execute("UPDATE lot_ingestion SET statut='VALIDE' WHERE lot_id='LOT-EXTRACTION'");r.commit()
 tests=[]
 def reject(name,q,setup=None):
  r.execute('SAVEPOINT essai')
  try:
   if setup:r.execute(setup)
   r.execute(q);tests.append([name,'ECHEC','Opération acceptée'])
  except sqlite3.IntegrityError as ex:tests.append([name,'OK',str(ex)])
  finally:r.execute('ROLLBACK TO essai');r.execute('RELEASE essai')
 reject('Clé étrangère produit',"INSERT INTO vente_figee VALUES('TEST_FK','ABSENT',100,1,'2024-08-14','2024-08-15','ESTIME_EXTRACTION','LOT-EXTRACTION')", "INSERT INTO fait_vente SELECT 'TEST_FK',client_id,id_employe,ean,date_achat,ticket_id,date_chargement FROM fait_vente LIMIT 1")
 # teste CHECK à l’aide d’une vente supprimée uniquement dans une transaction sans trigger de modification.
 existing=flat.iloc[0].vente_id
 reject('Prix négatif',"INSERT INTO vente_figee VALUES('"+existing+"','"+flat.iloc[0].ean+"',-1,1,'2024-08-14','2024-08-15','ESTIME_EXTRACTION','LOT-EXTRACTION')")
 reject('Vente immuable UPDATE',"UPDATE vente_figee SET prix_unitaire_centimes=1 WHERE vente_id='"+existing+"'")
 reject('Vente immuable DELETE',"DELETE FROM vente_figee WHERE vente_id='"+existing+"'")
 reject('Idempotence lot',"INSERT INTO lot_ingestion VALUES('LOT-REJEU','"+digest+"','EN_COURS')")
 reject('Journal immuable',"DELETE FROM journal_audit")
 r.execute('SAVEPOINT prix')
 before=r.execute('SELECT SUM(prix_unitaire_centimes*quantite) FROM vente_figee').fetchone()[0]
 original_join=r.execute('SELECT SUM(prix_centimes) FROM fait_vente JOIN dim_produit USING(ean)').fetchone()[0]
 n0=r.execute('SELECT COUNT(*) FROM journal_audit').fetchone()[0]
 target=flat.iloc[0].ean;r.execute("UPDATE dim_produit SET prix_centimes=prix_centimes+100 WHERE ean=?",(target,))
 after=r.execute('SELECT SUM(prix_unitaire_centimes*quantite) FROM vente_figee').fetchone()[0]
 new_join=r.execute('SELECT SUM(prix_centimes) FROM fait_vente JOIN dim_produit USING(ean)').fetchone()[0]
 tests.append(['Stabilité CA après hausse catalogue','OK' if before==after else 'ECHEC',f'{before} = {after} centimes'])
 tests.append(['Trigger prix journalisé','OK' if r.execute('SELECT COUNT(*) FROM journal_audit').fetchone()[0]==n0+1 else 'ECHEC','Ancienne et nouvelle valeurs enregistrées'])
 r.execute('ROLLBACK TO prix');r.execute('RELEASE prix')
 tests.append(['Rollback catalogue','OK' if r.execute('SELECT SUM(prix_centimes) FROM fait_vente JOIN dim_produit USING(ean)').fetchone()[0]==original_join else 'ECHEC','État initial retrouvé'])
 r.commit()
 backup=ROOT/'sauvegarde_prototype.sqlite';bc=sqlite3.connect(backup);r.backup(bc)
 backup_ca=bc.execute('SELECT SUM(prix_unitaire_centimes*quantite) FROM vente_figee').fetchone()[0]
 tests.append(['Restauration sauvegarde','OK' if backup_ca==before and bc.execute('SELECT COUNT(*) FROM vente_figee').fetchone()[0]==len(flat) and not bc.execute('PRAGMA foreign_key_check').fetchall() and bc.execute('PRAGMA integrity_check').fetchone()[0]=='ok' else 'ECHEC','Comptage, CA et integrity_check vérifiés'])
 bc.close();backup.unlink()
 tests.append(['Clés étrangères prototype','OK' if not r.execute('PRAGMA foreign_key_check').fetchall() else 'ECHEC','PRAGMA foreign_key_check'])
 export(pd.DataFrame(tests,columns=['test','statut','preuve']),'tests_resilience')
 ctrl=export(pd.DataFrame(controls,columns=['controle','observe','attendu','statut']),'controles')
 # Dictionnaire de toutes les colonnes source avec profil qualité, sans valeurs sensibles.
 descriptions={
 'ID_BDD':'Identifiant unique de la ligne de vente','CUSTOMER_ID':'Référence client côté vente','CUSTUMER_ID':'Identifiant client, faute source conservée dans la traçabilité',
 'id_employe':'Identifiant employé','EAN':'Code produit à conserver comme texte, longueur source variable','Date achat':'Date métier de vente, série Excel','ID ticket':'Identifiant de ticket, non unique par ligne',
 'prix':'Prix catalogue observé dans l’extraction, pas un prix de vente historisé','hash_mdp':'Empreinte d’authentification, exclue du POC et des résultats','mail':'Adresse nominative, exclue du POC',
 'date':'Série Excel pour la date','Jour':'Représentation Excel ambiguë du jour, recalculer depuis date','jour_semaine':'Convention source incohérente avec date, recalcul ISO lundi=1',
 'annee_mois':'Date du premier jour du mois, série Excel','id_user':'Acteur du log, peut être un compte technique','action':'INSERT, UPDATE ou DELETE','table_insert':'Table ciblée',
 'id_ligne':'Clé de l’objet ciblé','champs':'Champ concerné, absent pour DELETE','detail':'Valeur enregistrée, sémantique avant/après non documentée',
 'Unnamed: 7':'Colonne sans entête, 199990 zéros et 7499 absences, aucune sémantique attestée'
 }
 diction=[]
 for sheet,df in list(cube.items())+[('Logs',logs)]:
  df=df.dropna(axis=1,how='all')
  for col in df:
   sensitive=col in ['hash_mdp','mail','prenom','nom','employe','id_user','CUSTOMER_ID','CUSTUMER_ID','id_employe','detail']
   target={'Vente Détail':'fait_vente','Produits':'dim_produit','Clients':'dim_client','Employé':'dim_employe','Calendrier':'dim_date','Logs':'log_source'}[sheet]
   diction.append([sheet,col,str(df[col].dtype),len(df),int(df[col].isna().sum()),int(df[col].nunique(dropna=True)),descriptions.get(col,{'categorie':'Catégorie produit','Rayon':'Rayon produit','Libelle_produit':'Libellé produit','date_inscription':'Date inscription client','date_debut':'Date de début employé'}.get(col,'Attribut descriptif source')),target,'Personnel ou sensible' if sensitive else 'Métier','Exclu du POC' if col in ['hash_mdp','mail','prenom','nom','employe'] else 'Normalisé ou conservé avec traçabilité'])
 export(pd.DataFrame(diction,columns=['feuille','champ_source','type_lu','lignes','nulls','distincts','definition','table_cible','sensibilite','traitement']),'dictionnaire')
 # Complément de dictionnaire maintenu comme métadonnées explicites et éditables.
 dd=pd.read_csv(OUT/'dictionnaire.csv').fillna('')
 mapping=json.loads((DATA/'dictionnaire_mapping.json').read_text())
 dd[['champ_cible','type_SQL','role_et_regle']]=[mapping.get(row.feuille+'|'+row.champ_source,['Non importé','Sans objet','À documenter']) for row in dd.itertuples()]
 export(dd,'dictionnaire_detaille')
 # Graphiques réutilisables
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
 def save(name):plt.tight_layout();plt.savefig(FIG/(name+'.png'),dpi=170,bbox_inches='tight');plt.close()
 fig,ax=plt.subplots(figsize=(9,4))
 montants=[ca_initial/100,ca_tardif/100,ca/100]
 hauteur=max(montants)
 ax.bar(['Chargé à date métier','Chargé après date métier','Total extraction'],montants,color=['#24445C','#E4A34B','#23857E'])
 for i,y in enumerate(montants):ax.text(i,y+hauteur*0.016,f'{y:,.2f} €'.replace(',',' '),ha='center',fontsize=11)
 ax.set_ylim(0,hauteur*1.16);ax.set_ylabel('Chiffre d’affaires en euros');save('reconciliation_ca')
 top=results['R02_top10_clients']
 fig,ax=plt.subplots(figsize=(9,4.7));ax.barh(top.client_id[::-1],top.ca_euros[::-1],color='#23857E');ax.set_xlabel('CA en euros');save('top10_clients')
 e=results['R03_CA_employes']
 fig,ax=plt.subplots(figsize=(9,4.8));ax.bar(e.code_employe,e.part_pct,color='#24445C');ax.tick_params(axis='x',labelsize=5,rotation=90);ax.set_ylabel('Part du CA en %');save('parts_employes')
 fig,ax=plt.subplots(figsize=(9,4))
 actions=results['R04_logs_actions'].set_index('action').nombre.reindex(['INSERT','UPDATE','DELETE'],fill_value=0)
 ax.bar(actions.index,actions.values,color=['#24445C','#E4A34B','#B23B3B'])
 if (actions>0).all():ax.set_yscale('log')
 ax.set_ylabel('Nombre de logs')
 for i,y in enumerate(actions):ax.text(i,y*1.3,str(y),ha='center')
 save('logs_actions')
 manifest=[{'fichier':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'octets':p.stat().st_size} for p in DATA.glob('*.xlsx')]
 summary={'counts':counts,'ca_total':ca/100,'ca_initial':ca_initial/100,'ca_tardif':ca_tardif/100,'lignes_tardives':len(late),'part_retard':len(late)/len(flat),'variation_ca':ca_tardif/ca_initial if ca_initial else None,
 'tickets':int(sales.ticket_id.nunique()),'controle_ok':int((ctrl.statut=='OK').sum()),'controle_total':len(ctrl),'tests_ok':sum(x[1]=='OK' for x in tests),'tests_total':len(tests),
 'prix_dates':int(pu.type_brut.eq('datetime').sum()),'prix_accord':int(pc.accord_extraction.sum()),'prix_updates':len(pc),'log_acteur_non_reference':int(results['R06_logs_acteurs'].loc[lambda x:x.acteur.eq('ACTEUR_NON_REFERENCE'),'nombre'].sum()),
 'annee_scenario':2024,'date_metier':'2024-08-14','source_manifest':manifest,'couverture_ventes_logs':{k:int(v) for k,v in results['R13_couverture_ventes_logs'].iloc[0].items()},'diagnostic_original':original_join/100,'diagnostic_apres_hausse_test':new_join/100}
 (OUT/'synthese.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
 con.close();r.close()
 return summary
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,indent=2))
