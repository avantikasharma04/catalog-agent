CREATE TABLE IF NOT EXISTS suppliers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mappings (
    id BIGSERIAL PRIMARY KEY,
    supplier_id TEXT NOT NULL REFERENCES suppliers(id),
    version INTEGER NOT NULL,
    source_columns JSONB NOT NULL,
    mapping JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'approved', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_at TIMESTAMPTZ,
    UNIQUE (supplier_id, version)
);

DROP INDEX IF EXISTS one_approved_mapping;

CREATE UNIQUE INDEX IF NOT EXISTS one_mapping_per_layout
    ON mappings (supplier_id, source_columns);

CREATE TABLE IF NOT EXISTS files (
    id BIGSERIAL PRIMARY KEY,
    supplier_id TEXT NOT NULL REFERENCES suppliers(id),
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (supplier_id, sha256)
);

CREATE TABLE IF NOT EXISTS products (
    id BIGSERIAL PRIMARY KEY,
    supplier_id TEXT NOT NULL REFERENCES suppliers(id),
    supplier_sku TEXT NOT NULL,
    file_id BIGINT REFERENCES files(id),
    data JSONB NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ready', 'drafted', 'approved', 'published')),
    shopify_id TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (supplier_id, supplier_sku)
);

CREATE TABLE IF NOT EXISTS review_items (
    id BIGSERIAL PRIMARY KEY,
    supplier_id TEXT NOT NULL REFERENCES suppliers(id),
    supplier_sku TEXT,
    file_id BIGINT REFERENCES files(id),
    raw JSONB NOT NULL,
    data JSONB NOT NULL,
    problems JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS traces (
    id BIGSERIAL PRIMARY KEY,
    file_id BIGINT REFERENCES files(id),
    supplier_sku TEXT,
    step TEXT NOT NULL,
    detail JSONB NOT NULL,
    seconds REAL,
    cost_usd NUMERIC(10, 6),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE review_items ADD COLUMN IF NOT EXISTS suggestions JSONB NOT NULL DEFAULT '[]';

ALTER TABLE products ADD COLUMN IF NOT EXISTS raw JSONB;

UPDATE products p SET raw = (
    SELECT t.detail->'raw' FROM traces t
    WHERE t.step = 'product' AND t.file_id = p.file_id AND t.supplier_sku = p.supplier_sku
    ORDER BY t.id DESC LIMIT 1
) WHERE raw IS NULL;

ALTER TABLE review_items DROP CONSTRAINT IF EXISTS review_items_status_check;

ALTER TABLE review_items ADD CONSTRAINT review_items_status_check
    CHECK (status IN ('open', 'resolved', 'rejected', 'superseded'));
