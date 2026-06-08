-- Requêtes d'analyse sur la couche Gold (table de faits gold_order_facts)
-- Granularité : une ligne = un produit acheté dans une commande


-- 1. Croissance du CA mois par mois (Month-over-Month)
-- Utilise une window function (LAG) pour comparer chaque mois au précédent
WITH monthly AS (
    SELECT
        date_trunc('month', order_date)::date AS month,
        SUM(revenue) AS revenue
    FROM gold_order_facts
    GROUP BY 1
)
SELECT
    month,
    revenue,
    LAG(revenue) OVER (ORDER BY month) AS revenue_prev_month,
    ROUND(
        100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
        / NULLIF(LAG(revenue) OVER (ORDER BY month), 0),
        1
    ) AS growth_pct
FROM monthly
ORDER BY month;


-- 2. Segmentation clients façon RFM (Récence / Fréquence / Montant)
-- Récence = jours depuis la dernière commande (par rapport à la date la plus récente du dataset)
-- Fréquence = nombre de commandes distinctes
-- Montant = chiffre d'affaires total généré
WITH reference_date AS (
    SELECT MAX(order_date) AS max_date FROM gold_order_facts
),
customer_stats AS (
    SELECT
        f.customer_id,
        f.region,
        (SELECT max_date FROM reference_date) - MAX(f.order_date) AS recency_days,
        COUNT(DISTINCT f.order_id) AS frequency,
        SUM(f.revenue) AS monetary
    FROM gold_order_facts f
    GROUP BY f.customer_id, f.region
)
SELECT
    customer_id,
    region,
    recency_days,
    frequency,
    ROUND(monetary, 2) AS monetary,
    NTILE(4) OVER (ORDER BY recency_days DESC) AS recency_score,   -- 1 = récent, 4 = ancien
    NTILE(4) OVER (ORDER BY frequency ASC) AS frequency_score,     -- 4 = fréquent
    NTILE(4) OVER (ORDER BY monetary ASC) AS monetary_score        -- 4 = gros montant
FROM customer_stats
ORDER BY monetary DESC
LIMIT 20;


-- 3. Panier moyen par région (Average Order Value)
SELECT
    region,
    COUNT(DISTINCT order_id) AS nb_orders,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(revenue) / COUNT(DISTINCT order_id), 2) AS avg_order_value
FROM gold_order_facts
GROUP BY region
HAVING COUNT(DISTINCT order_id) >= 10   -- exclut les régions anecdotiques
ORDER BY avg_order_value DESC;


-- 4. Cohortes de clients : rétention par mois d'acquisition
-- Pour chaque client, on détermine son mois de première commande (cohorte),
-- puis on mesure combien de clients de cette cohorte sont encore actifs N mois plus tard
WITH first_order AS (
    SELECT
        customer_id,
        date_trunc('month', MIN(order_date))::date AS cohort_month
    FROM gold_order_facts
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT
        f.customer_id,
        fo.cohort_month,
        date_trunc('month', f.order_date)::date AS activity_month
    FROM gold_order_facts f
    JOIN first_order fo ON fo.customer_id = f.customer_id
)
SELECT
    cohort_month,
    (DATE_PART('year', activity_month) - DATE_PART('year', cohort_month)) * 12
        + (DATE_PART('month', activity_month) - DATE_PART('month', cohort_month)) AS month_number,
    COUNT(DISTINCT customer_id) AS active_customers
FROM activity
GROUP BY cohort_month, month_number
ORDER BY cohort_month, month_number;


-- 5. Produits souvent achetés ensemble (analyse de panier / market basket)
-- Auto-jointure sur les commandes pour trouver les paires de produits co-achetées
SELECT
    a.product_name AS product_a,
    b.product_name AS product_b,
    COUNT(DISTINCT a.order_id) AS times_bought_together
FROM gold_order_facts a
JOIN gold_order_facts b
    ON a.order_id = b.order_id
    AND a.product_id < b.product_id   -- évite les doublons (A,B)/(B,A) et les paires (A,A)
GROUP BY a.product_name, b.product_name
HAVING COUNT(DISTINCT a.order_id) >= 50
ORDER BY times_bought_together DESC
LIMIT 15;


-- 6. Top clients par chiffre d'affaires, avec leur part du CA total
-- Démontre l'usage d'une window function pour un calcul de proportion
SELECT
    customer_id,
    region,
    ROUND(SUM(revenue), 2) AS customer_revenue,
    ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2) AS pct_of_total_revenue
FROM gold_order_facts
GROUP BY customer_id, region
ORDER BY customer_revenue DESC
LIMIT 10;
