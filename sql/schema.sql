CREATE TABLE IF NOT EXISTS provinces (
    code TEXT PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    pihps_province_id INTEGER UNIQUE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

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

CREATE INDEX IF NOT EXISTS idx_daily_prices_province_commodity_date
    ON daily_prices (province_code, commodity_id, price_date DESC);

INSERT INTO provinces (code, slug, name, pihps_province_id, is_active) VALUES
    ('73', 'sulsel', 'Sulawesi Selatan', 26, TRUE),
    ('31', 'dki_jakarta', 'DKI Jakarta', 13, TRUE),
    ('32', 'jawa_barat', 'Jawa Barat', 12, TRUE),
    ('33', 'jawa_tengah', 'Jawa Tengah', 14, TRUE),
    ('35', 'jawa_timur', 'Jawa Timur', 16, TRUE),
    ('12', 'sumatera_utara', 'Sumatera Utara', 2, TRUE)
ON CONFLICT (code) DO UPDATE SET
    slug = EXCLUDED.slug,
    name = EXCLUDED.name,
    pihps_province_id = EXCLUDED.pihps_province_id,
    is_active = EXCLUDED.is_active;

INSERT INTO commodities (slug, name, unit) VALUES
    ('beras_medium', 'Beras Medium', 'kg'),
    ('cabai_rawit_merah', 'Cabai Rawit Merah', 'kg'),
    ('bawang_merah', 'Bawang Merah', 'kg'),
    ('telur_ayam_ras', 'Telur Ayam Ras', 'kg'),
    ('minyak_goreng_curah', 'Minyak Goreng Curah', 'liter'),
    ('daging_sapi', 'Daging Sapi', 'kg'),
    ('daging_ayam_ras', 'Daging Ayam Ras', 'kg'),
    ('bawang_putih', 'Bawang Putih', 'kg'),
    ('gula_pasir', 'Gula Pasir', 'kg')
ON CONFLICT (slug) DO NOTHING;
