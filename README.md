# Data Lake local — Architecture Médaillon (Bronze / Silver / Gold)

Pipeline de données de bout en bout, simulant un data lake d'entreprise sur un dataset
e-commerce réel : ingestion de données brutes, nettoyage progressif, agrégation métier,
puis exposition via SQL et visualisation BI — entièrement orchestré en local avec Docker.

## Stack technique

- **Docker / Docker Compose** : orchestration de l'ensemble des services
- **MinIO** : stockage objet compatible S3 — joue le rôle du data lake
- **PySpark (Apache Spark 3.5)** : traitement distribué des données entre les couches
- **PostgreSQL** : couche Gold, requêtable en SQL pour le reporting
- **Metabase** : visualisation BI et construction de dashboards sur la couche Gold
- **Dataset** : [Online Retail (UCI Machine Learning Repository)](https://archive.ics.uci.edu/dataset/352/online+retail)
  — ~542 000 transactions e-commerce d'un détaillant britannique (déc. 2010 – déc. 2011)

## Architecture

```
data/raw/ (CSV, dataset Online Retail adapté)
      │
      ▼
  Bronze   (MinIO, Parquet brut — données telles quelles)
      │       nettoyage, typage, dédoublonnage, filtrage qualité
      ▼
  Silver   (MinIO, Parquet nettoyé et typé)
      │       jointures, agrégations métier
      ▼
  Gold     (PostgreSQL — tables prêtes pour le reporting et le BI)
      │
      ▼
  Metabase (dashboards et requêtes d'analyse)
```

### Tables de la couche Gold

| Table | Granularité | Usage |
|---|---|---|
| `gold_order_facts` | une ligne = un produit acheté dans une commande | table de faits, base des analyses avancées (RFM, cohortes, paniers...) |
| `gold_monthly_revenue` | CA agrégé par mois et région | reporting / dashboards |
| `gold_top_products` | quantités et CA agrégés par produit | reporting / dashboards |

## Démarrage

1. Démarrer les services :
   ```
   docker compose up -d
   ```

2. Créer les buckets MinIO `bronze` et `silver` (console http://localhost:9001,
   identifiants `minioadmin` / `minioadmin`, ou client `mc`).

3. Préparer les données sources : télécharger le dataset Online Retail (UCI) dans
   `data/raw/`, puis lancer le script d'adaptation qui le reformate en
   `orders.csv` / `customers.csv` / `products.csv` :
   ```
   python scripts/prepare_raw_data.py
   ```

4. Exécuter les jobs PySpark dans l'ordre, depuis le conteneur Spark :
   ```
   docker exec datalake-spark /opt/spark/bin/spark-submit \
     --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 \
     /opt/jobs/bronze_ingest.py

   docker exec datalake-spark /opt/spark/bin/spark-submit \
     --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 \
     /opt/jobs/silver_transform.py

   docker exec datalake-spark /opt/spark/bin/spark-submit \
     --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 \
     /opt/jobs/gold_aggregate.py
   ```

5. Explorer les résultats :
   - **SQL** : `docker exec -it datalake-postgres psql -U datalake -d gold`
     (voir [sql/analysis_queries.sql](sql/analysis_queries.sql) pour des requêtes d'analyse prêtes à l'emploi)
   - **BI** : Metabase sur http://localhost:3000, connecté à la base `gold` (host `postgres`, port `5432`)
   - **Data lake** : console MinIO sur http://localhost:9001 pour explorer les couches Bronze/Silver en Parquet

## Tests

La logique de transformation (nettoyage Silver, agrégations Gold) est couverte par des
tests unitaires PySpark, exécutés avec une `SparkSession` locale (`local[1]`) à l'intérieur
du conteneur Spark — pas besoin de Java ni de PySpark en local :

```
docker exec datalake-spark pip3 install --quiet pytest

docker exec \
  -e PYTHONPATH=/opt/spark/python:/opt/spark/python/lib/py4j-0.10.9.7-src.zip:/opt/spark/python/lib/pyspark.zip \
  -w /opt datalake-spark python3 -m pytest tests -v
```

Les tests couvrent notamment la régression du bug de dédoublonnage rencontré en pratique
(`test_clean_orders_dedupes_on_order_and_product_not_order_alone`) ainsi que le typage,
le filtrage des lignes incomplètes et les agrégations/jointures de la couche Gold.

## Résultats et enseignements clés

- **Saisonnalité forte** : pic de chiffre d'affaires en septembre-novembre 2011 (+50% de croissance
  mois sur mois sur certains mois), cohérent avec des achats de fin d'année
- **Concentration de la valeur** : le top 10 des clients représente une part disproportionnée du
  CA total — un client basé aux Pays-Bas génère à lui seul ~3,4% du chiffre d'affaires
- **Produits phares** : le "Regency Cakestand 3 Tier" est le produit générant le plus de CA
  (~132 k£), tandis que le "White Hanging Heart T-Light Holder" est le plus vendu en volume
- **Affinités produits** : certaines familles de produits (sacs déjeuner, réveils Bakelike...)
  sont fréquemment achetées ensemble — utile pour des recommandations ou du merchandising

## Défis rencontrés et résolus

Travailler sur un dataset réel (plutôt que des données synthétiques parfaites) a fait
émerger plusieurs problèmes concrets de pipeline et de qualité de données :

1. **Image Docker obsolète** : `bitnami/spark:3.5` n'était plus disponible sur Docker Hub
   (Bitnami a retiré ses anciens tags gratuits). Bascule vers l'image officielle
   `apache/spark:3.5.1`, maintenue active via `tail -f /dev/null` pour exécuter les jobs
   à la demande avec `spark-submit`.

2. **Mauvaise clé de dédoublonnage** : le job Silver dédupliquait initialement sur `order_id`
   seul. Or dans ce dataset, une commande contient plusieurs lignes (une par produit) —
   ce qui collapsait chaque commande multi-produits en une seule ligne (542k → 22k lignes).
   Correction : dédoublonnage sur la clé composite `(order_id, product_id)`, qui identifie
   réellement une ligne de commande unique.

3. **Identifiants clients corrompus par le typage** : `CustomerID` était lu comme un flottant
   à cause des valeurs manquantes dans la source Excel (`17850.0` au lieu de `17850`),
   ce qui aurait cassé les jointures en aval. Corrigé en amont via un cast en entier
   nullable (`Int64`) lors de l'adaptation du dataset.

4. **Données manquantes significatives** : ~25% des transactions n'ont pas de `CustomerID`
   renseigné (achats anonymes). Décision de modélisation documentée : ces lignes sont
   filtrées en couche Silver, qui exige un client identifié pour les analyses customer-centric.

5. **Référentiel produit incohérent** : l'analyse de panier a révélé que 4 codes produits
   différents (`23200`, `23202`, `23203`, `23209`) partagent le même libellé `"mailout"` —
   un cas concret de mauvaise normalisation côté source, qui rappelle de toujours
   utiliser la clé technique (`product_id`) plutôt que le libellé pour les jointures/regroupements.

## Structure du repo

```
datalake-project/
├── docker-compose.yml          # MinIO, PostgreSQL, Spark, Metabase
├── jobs/
│   ├── common.py               # configuration Spark partagée (S3A, JDBC)
│   ├── bronze_ingest.py        # CSV brut → Parquet Bronze
│   ├── silver_transform.py     # nettoyage Bronze → Silver
│   └── gold_aggregate.py       # agrégations Silver → tables Gold (PostgreSQL)
├── scripts/
│   └── prepare_raw_data.py     # adapte le dataset Online Retail (UCI) au schéma attendu
├── tests/
│   ├── conftest.py             # fixture SparkSession locale pour les tests
│   ├── test_silver_transform.py
│   ├── test_gold_aggregate.py
│   └── requirements-test.txt
├── data/raw/                   # fichiers CSV sources
├── sql/
│   ├── init.sql                # création des tables Gold
│   └── analysis_queries.sql    # requêtes d'analyse avancées (RFM, cohortes, paniers...)
└── README.md
```

## Pistes d'extension

- Orchestration avec Airflow ou Dagster (au lieu d'exécutions manuelles de `spark-submit`)
- Ingestion incrémentale (partitionnement par date, traitement delta plutôt que `overwrite`)
- Tests de qualité de données automatisés (Great Expectations, dbt tests)
- Passage en streaming avec Kafka + Spark Structured Streaming
