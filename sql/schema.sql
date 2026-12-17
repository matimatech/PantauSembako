CREATE TABLE IF NOT EXISTS commodities (
    id SERIAL PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    unit TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_prices (
    id SERIAL PRIMARY KEY,
    price_date DATE NOT NULL,
    commodity_id INTEGER NOT NULL REFERENCES commodities(id),
    source TEXT NOT NULL,
    market_type TEXT NOT NULL,
    province_code TEXT NOT NULL,
    price_idr INTEGER,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_daily_prices_grain UNIQUE (
        price_date,
        commodity_id,
        source,
        market_type,
        province_code
    )
);

CREATE INDEX IF NOT EXISTS idx_daily_prices_commodity_date
    ON daily_prices (commodity_id, price_date DESC);

INSERT INTO commodities (slug, name, unit) VALUES
    ('beras_medium', 'Beras Medium', 'kg'),
    ('cabai_rawit_merah', 'Cabai Rawit Merah', 'kg'),
    ('bawang_merah', 'Bawang Merah', 'kg'),
    ('telur_ayam_ras', 'Telur Ayam Ras', 'kg'),
    ('minyak_goreng_curah', 'Minyak Goreng Curah', 'liter')
ON CONFLICT (slug) DO NOTHING;
