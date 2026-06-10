# Guide opérationnel — Lancer et accéder au projet

Ce guide couvre tout ce qu'il faut faire pour démarrer le pipeline de A à Z et accéder aux données dans chaque couche.

---

## Prérequis

- Docker Desktop lancé et opérationnel
- Python 3.x installé localement (pour le script de préparation du dataset)
- Le dataset source `Online Retail.xlsx` (UCI) placé dans `data/raw/` avant de lancer le pipeline

---

## Étape 1 — Démarrer tous les services

```powershell
cd "c:\Users\a.hafid\Desktop\interview skills\datalake-project"
docker compose up -d
```

Vérifier que tout tourne :

```powershell
docker compose ps
```

Résultat attendu : 4 conteneurs en statut `Up`

| Conteneur | Rôle |
|---|---|
| `datalake-minio` | Stockage objet (data lake Bronze/Silver) |
| `datalake-postgres` | Base SQL (couche Gold) |
| `datalake-spark` | Moteur de traitement PySpark |
| `datalake-metabase` | Dashboard BI |

---

## Étape 2 — Préparer les données sources (une seule fois)

Adapter le dataset brut `Online Retail.xlsx` au format attendu par le pipeline
(génère `orders.csv`, `customers.csv`, `products.csv` dans `data/raw/`) :

```powershell
python scripts/prepare_raw_data.py
```

Résultat attendu :
```
orders: 541909 lignes
customers: 4372 lignes
products: 3958 lignes
```

---

## Étape 3 — Créer les buckets MinIO (une seule fois)

```powershell
docker exec datalake-minio mc alias set local http://localhost:9000 minioadmin minioadmin
docker exec datalake-minio mc mb local/bronze local/silver
```

---

## Étape 4 — Lancer les jobs PySpark dans l'ordre

### Job Bronze — Ingestion (CSV brut → Parquet dans MinIO)

```powershell
docker exec datalake-spark /opt/spark/bin/spark-submit `
  --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 `
  /opt/jobs/bronze_ingest.py
```

Résultat attendu :
```
[bronze] orders: 541909 lignes ingérées
[bronze] customers: 4372 lignes ingérées
[bronze] products: 3958 lignes ingérées
```

---

### Job Silver — Nettoyage (Bronze → Silver dans MinIO)

```powershell
docker exec datalake-spark /opt/spark/bin/spark-submit `
  --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 `
  /opt/jobs/silver_transform.py
```

Résultat attendu :
```
[silver] orders: 396681 | customers: 4372 | products: 3958
```

> Les ~145k lignes filtrées correspondent aux commandes sans `CustomerID` renseigné
> (~25% du dataset source — achats anonymes filtrés volontairement en couche Silver).

---

### Job Gold — Agrégations (Silver → tables PostgreSQL)

```powershell
docker exec datalake-spark /opt/spark/bin/spark-submit `
  --packages org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.7.3 `
  /opt/jobs/gold_aggregate.py
```

Résultat attendu :
```
[gold] gold_monthly_revenue: 301 lignes
[gold] gold_top_products: 3684 lignes
[gold] gold_order_facts: 396681 lignes
```

---

## Étape 5 — Accéder aux données

### Couches Bronze et Silver (MinIO)

**Interface web :**
```
http://localhost:9001
identifiant : minioadmin
mot de passe : minioadmin
```

Naviguer vers le bucket `bronze` ou `silver` pour explorer les fichiers Parquet.

**En ligne de commande :**

```powershell
# Lister le contenu du bucket Bronze
docker exec datalake-minio mc ls --recursive local/bronze

# Lister le contenu du bucket Silver
docker exec datalake-minio mc ls --recursive local/silver
```

---

### Couche Gold (PostgreSQL)

**Console SQL interactive :**

```powershell
docker exec -it datalake-postgres psql -U datalake -d gold
```

Commandes utiles dans le shell `psql` :

```sql
-- Lister les tables disponibles
\dt

-- Chiffre d'affaires mensuel par région
SELECT * FROM gold_monthly_revenue ORDER BY year_month DESC LIMIT 10;

-- Top produits par chiffre d'affaires
SELECT * FROM gold_top_products ORDER BY total_revenue DESC LIMIT 10;

-- Table de faits complète (base des analyses avancées)
SELECT * FROM gold_order_facts LIMIT 10;
```

Pour quitter : `\q`

**Requêtes d'analyse avancées** (RFM, cohortes, croissance MoM, market basket...) :

Ouvrir `sql/analysis_queries.sql` et coller les requêtes souhaitées dans le shell `psql`.

---

### Dashboard Metabase

```
http://localhost:3000
```

Se connecter avec le compte admin créé lors de la première configuration.

---

## Étape 6 — Lancer les tests unitaires PySpark

```powershell
# Installer pytest dans le conteneur Spark (à faire une fois par démarrage du conteneur)
docker exec datalake-spark pip3 install --quiet pytest

# Lancer la suite de tests
docker exec `
  -e PYTHONPATH=/opt/spark/python:/opt/spark/python/lib/py4j-0.10.9.7-src.zip:/opt/spark/python/lib/pyspark.zip `
  -w /opt datalake-spark python3 -m pytest tests -v
```

Résultat attendu : `7 passed`

---

## Arrêter les services

```powershell
docker compose down
```

> Les données sont **persistées** dans des volumes Docker (`minio-data`, `postgres-data`,
> `metabase-data`) — elles survivent à un `docker compose down` et sont restaurées
> au prochain `docker compose up -d`.

---

## Résumé des accès

| Couche | Interface | URL / commande |
|---|---|---|
| Bronze (Parquet brut) | Console MinIO | http://localhost:9001 |
| Silver (Parquet nettoyé) | Console MinIO | http://localhost:9001 |
| Gold (SQL) | psql | `docker exec -it datalake-postgres psql -U datalake -d gold` |
| Dashboard BI | Metabase | http://localhost:3000 |
| Tests unitaires | Terminal | `docker exec ... python3 -m pytest tests -v` |
