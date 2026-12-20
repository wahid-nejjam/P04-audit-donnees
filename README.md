# P04 · SuperSmartMarket · Audit d'un environnement de données

**Expliquer les écarts de chiffre d'affaires et proposer un stockage plus résilient**

**Auteur : NEJJAM Wahid** — Parcours Expert Data Engineer et Sciences des Données  
**OpenClassrooms · Projet de formation** · Version portfolio

![Python](https://img.shields.io/badge/Python-17324D?style=flat-square) ![Pandas](https://img.shields.io/badge/Pandas-17324D?style=flat-square) ![SQL](https://img.shields.io/badge/SQL-17324D?style=flat-square) ![SQLite](https://img.shields.io/badge/SQLite-17324D?style=flat-square) ![Audit](https://img.shields.io/badge/Audit-17324D?style=flat-square)

> Étude pédagogique. Les valeurs sont celles des livrables d'origine, pas une mesure actualisée ni un environnement de production. Les données sources ne sont pas redistribuées.


## 1. Contexte et mission

Le cas d'étude SuperSmartMarket nécessite de vérifier les indicateurs BI, d'expliquer un écart de chiffre d'affaires et d'évaluer des mesures de fiabilisation. L'audit s'appuie sur une extraction OLAP et des logs, puis sur deux bases SQLite construites localement.

| Indicateur du POC | Résultat documenté |
|---|---:|
| Ventes analysées | 41 377 |
| Ventes chargées tardivement | 1 379 |
| Contrôles techniques réussis | 28/28 |
| Tests de résilience réussis | 11/11 |

## 2. Analyse fonctionnelle

![Bête à cornes — audit](docs/visuels/bete-a-cornes.png)

[Diagramme explicatif](docs/visuels/diagramme-explicatif.png) · [Pieuvre](docs/visuels/pieuvre.png) · [FAST](docs/visuels/fast.png) · [Contraintes](docs/visuels/contraintes.png) · [Hiérarchisation](docs/visuels/hierarchisation.png)

## 3. Workflow technique

```mermaid
flowchart LR
 A[Extraction OLAP et logs] --> B[Contrôles de qualité]
 B --> C[Base diagnostic SQLite]
 C --> D[Requêtes R01 à R13]
 D --> E[Rapprochement ventes et logs]
 E --> F[Prototype résilient et tests]
 F --> G[Restitution et recommandations]
```

Le notebook documente les contrôles d'intégrité et le rapprochement. Le dossier [sql](sql/) contient les schémas de diagnostic et de prototype, ainsi que les 13 analyses. Le [dictionnaire technique](docs/dictionnaire-technique.csv) décrit les champs et traitements sans afficher de lignes source.

## 4. Résultats agrégés

![Rapprochement du chiffre d'affaires](docs/visuels/reconciliation-ca.png)

La reconstruction du chiffre d'affaires donne 275 186,59 € chargés à la date métier, puis 9 057,29 € chargés tardivement, soit 284 243,88 € au total. L'écart résiduel est nul dans ce POC. Les montants utilisent le prix catalogue extrait et une unité par ligne ; ce ne sont pas des montants de caisse certifiés.

![KPI de qualité et de résilience](docs/visuels/dashboard-kpi.png)

## 5. Reproduire dans un espace privé

Les sources de l'exercice contiennent des attributs nominatifs et d'authentification. Elles sont exclues par design : ne jamais les télécharger dans ce dépôt public.

Avec autorisation d'accès, placer `extraction_olap.xlsx` et `logs.xlsx` dans le dossier local `data/`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python analyse_audit.py
python -m jupyter lab
```

Le script produit les bases SQLite, les résultats et les figures analytiques locales. Exécuter le [notebook](notebook.ipynb) uniquement dans un environnement autorisé. Ne jamais republier ses sorties détaillées.

## 6. Pilotage, recommandations et limites

![Planning prévisionnel du POC](docs/visuels/planning.png)

Le prototype démontre le gel des prix, des contrôles d'intégrité et un journal d'audit local. La production nécessite une recette métier, une politique d'habilitation, une stratégie de sauvegarde et une supervision de la fraîcheur des données. Un journal SQLite n'est pas inviolable face à un administrateur. Les 11 tests sont ceux du POC, pas d'une production.

## Confidentialité et traçabilité

- Ne jamais versionner les données brutes, les identifiants, les mots de passe, les jetons, les fichiers de configuration secrets ou les sorties détaillées.
- Les sources d'origine, leurs éventuels droits de réutilisation et les versions exactes des extractions doivent être vérifiés avant une redistribution.
- Le notebook contient le code et des visuels de référence. Les tables de sortie détaillées ont été retirées ; il n'a pas été réexécuté dans ce dossier portfolio.
- Ce dépôt n'inclut ni les documents de correction pédagogique, ni les notes de soutenance privées.

