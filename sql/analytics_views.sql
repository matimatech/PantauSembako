-- Alert history table (supports 3-day cooldown per province, commodity, market, and rule)
CREATE TABLE IF NOT EXISTS price_alerts (
    id SERIAL PRIMARY KEY,
    alert_date DATE NOT NULL,
    province_code TEXT NOT NULL DEFAULT '73',
    commodity_id INTEGER NOT NULL REFERENCES commodities(id),
    source TEXT NOT NULL,
    market_type TEXT NOT NULL,
    rule_code TEXT NOT NULL,
    price_idr INTEGER NOT NULL,
    reference_price_idr INTEGER,
    pct_change NUMERIC(6, 2),
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_price_alerts_daily UNIQUE (
        alert_date,
        province_code,
        commodity_id,
        source,
        market_type,
        rule_code
    )
);

-- Safe idempotent migration for existing single-province databases
ALTER TABLE price_alerts
    ADD COLUMN IF NOT EXISTS province_code TEXT NOT NULL DEFAULT '73';

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_price_alerts_daily'
          AND conrelid = 'price_alerts'::regclass
          AND array_length(conkey, 1) = 5
    ) THEN
        ALTER TABLE price_alerts DROP CONSTRAINT uq_price_alerts_daily;
        ALTER TABLE price_alerts ADD CONSTRAINT uq_price_alerts_daily UNIQUE (
            alert_date,
            province_code,
            commodity_id,
            source,
            market_type,
            rule_code
        );
    END IF;
END $$;

DROP INDEX IF EXISTS idx_price_alerts_cooldown;
CREATE INDEX IF NOT EXISTS idx_price_alerts_cooldown
    ON price_alerts (province_code, commodity_id, source, market_type, rule_code, alert_date DESC);

-- Daily price metrics using SQL window functions (excludes current day from baselines)
CREATE OR REPLACE VIEW v_daily_price_metrics AS
WITH windowed AS (
    SELECT
        dp.price_date,
        dp.commodity_id,
        c.slug AS commodity_slug,
        c.name AS commodity_name,
        c.unit,
        dp.source,
        dp.market_type,
        dp.province_code,
        dp.price_idr,
        LAG(dp.price_idr) OVER (
            PARTITION BY dp.commodity_id, dp.source, dp.market_type, dp.province_code
            ORDER BY dp.price_date
        ) AS prev_day_price,
        AVG(dp.price_idr) OVER (
            PARTITION BY dp.commodity_id, dp.source, dp.market_type, dp.province_code
            ORDER BY dp.price_date
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS ma7_prev,
        MAX(dp.price_idr) OVER (
            PARTITION BY dp.commodity_id, dp.source, dp.market_type, dp.province_code
            ORDER BY dp.price_date
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS max_30d_prev,
        COUNT(dp.price_idr) OVER (
            PARTITION BY dp.commodity_id, dp.source, dp.market_type, dp.province_code
            ORDER BY dp.price_date
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS history_days
    FROM daily_prices dp
    JOIN commodities c ON c.id = dp.commodity_id
    WHERE dp.price_idr IS NOT NULL
)
SELECT
    price_date,
    commodity_id,
    commodity_slug,
    commodity_name,
    unit,
    source,
    market_type,
    province_code,
    price_idr,
    prev_day_price,
    ROUND(((price_idr - prev_day_price)::NUMERIC / NULLIF(prev_day_price, 0)) * 100, 2) AS pct_vs_prev_day,
    ROUND(ma7_prev, 0)::INTEGER AS ma7_prev,
    ROUND(((price_idr - ma7_prev) / NULLIF(ma7_prev, 0)) * 100, 2) AS pct_vs_ma7,
    max_30d_prev,
    history_days,
    (history_days >= 5 AND price_idr > max_30d_prev) AS is_30d_high
FROM windowed;

-- Latest cross-market & cross-source comparison per province and commodity
DROP VIEW IF EXISTS v_latest_market_summary;
CREATE VIEW v_latest_market_summary AS
WITH latest_per_series AS (
    SELECT
        province_code,
        commodity_id,
        source,
        market_type,
        MAX(price_date) AS max_date
    FROM daily_prices
    WHERE price_idr IS NOT NULL
    GROUP BY province_code, commodity_id, source, market_type
),
latest_metrics AS (
    SELECT m.*
    FROM v_daily_price_metrics m
    JOIN latest_per_series latest
        ON latest.province_code = m.province_code
        AND latest.commodity_id = m.commodity_id
        AND latest.source = m.source
        AND latest.market_type = m.market_type
        AND latest.max_date = m.price_date
),
pivoted AS (
    SELECT
        m.province_code,
        COALESCE(p.name, m.province_code) AS province_name,
        m.commodity_slug,
        m.commodity_name,
        m.unit,
        MAX(m.price_idr) FILTER (WHERE m.source = 'pihps' AND m.market_type = 'big_market') AS pihps_wholesale_idr,
        MAX(m.price_date) FILTER (WHERE m.source = 'pihps' AND m.market_type = 'big_market') AS pihps_wholesale_date,
        MAX(m.price_idr) FILTER (WHERE m.source = 'pihps' AND m.market_type = 'traditional_market') AS pihps_retail_idr,
        MAX(m.price_date) FILTER (WHERE m.source = 'pihps' AND m.market_type = 'traditional_market') AS pihps_retail_date,

        MAX(m.price_idr) FILTER (WHERE m.source = 'sp2kp' AND m.market_type = 'retail_province') AS sp2kp_retail_idr,
        MAX(m.price_date) FILTER (WHERE m.source = 'sp2kp' AND m.market_type = 'retail_province') AS sp2kp_retail_date,

        MAX(m.pct_vs_ma7) FILTER (WHERE m.source = 'pihps' AND m.market_type = 'traditional_market') AS pihps_retail_pct_ma7,

        MAX(m.pct_vs_ma7) FILTER (WHERE m.source = 'sp2kp' AND m.market_type = 'retail_province') AS sp2kp_retail_pct_ma7
    FROM latest_metrics m
    LEFT JOIN provinces p ON p.code = m.province_code
    GROUP BY m.province_code, p.name, m.commodity_slug, m.commodity_name, m.unit
)
SELECT
    province_code,
    province_name,
    COALESCE(pihps_retail_date, sp2kp_retail_date, pihps_wholesale_date) AS price_date,
    commodity_slug,
    commodity_name,
    unit,
    pihps_wholesale_idr,
    pihps_wholesale_date,
    pihps_retail_idr,
    pihps_retail_date,
    sp2kp_retail_idr,
    sp2kp_retail_date,
    CASE
        WHEN pihps_retail_date = pihps_wholesale_date
        THEN pihps_retail_idr - pihps_wholesale_idr
    END AS wholesale_retail_spread_idr,
    CASE
        WHEN pihps_retail_date = pihps_wholesale_date
        THEN ROUND(
            ((pihps_retail_idr - pihps_wholesale_idr)::NUMERIC
                / NULLIF(pihps_wholesale_idr, 0)) * 100,
            2
        )
    END AS wholesale_retail_spread_pct,
    CASE
        WHEN pihps_retail_date = sp2kp_retail_date
        THEN pihps_retail_idr - sp2kp_retail_idr
    END AS cross_source_gap_idr,
    pihps_retail_pct_ma7,
    sp2kp_retail_pct_ma7
FROM pivoted
ORDER BY province_code, commodity_name;
