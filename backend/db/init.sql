CREATE TABLE IF NOT EXISTS clients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    sector VARCHAR(80) NOT NULL,
    country VARCHAR(60) NOT NULL,
    relationship_owner VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bankers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    role VARCHAR(80) NOT NULL,
    office VARCHAR(80) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS deals (
    id SERIAL PRIMARY KEY,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    counterparty_client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    title VARCHAR(160) NOT NULL,
    deal_type VARCHAR(60) NOT NULL,
    stage VARCHAR(60) NOT NULL,
    transaction_value NUMERIC(14, 2),
    probability INTEGER NOT NULL DEFAULT 50 CHECK (probability >= 0 AND probability <= 100),
    expected_close_date DATE,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT different_clients_for_deal CHECK (
        counterparty_client_id IS NULL OR counterparty_client_id <> client_id
    ),
    CONSTRAINT unique_deal_per_client UNIQUE (client_id, title)
);

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS counterparty_client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'different_clients_for_deal'
    ) THEN
        ALTER TABLE deals
        ADD CONSTRAINT different_clients_for_deal CHECK (
            counterparty_client_id IS NULL OR counterparty_client_id <> client_id
        );
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS deal_bankers (
    deal_id INTEGER NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    banker_id INTEGER NOT NULL REFERENCES bankers(id) ON DELETE CASCADE,
    role_on_deal VARCHAR(80) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (deal_id, banker_id)
);

CREATE TABLE IF NOT EXISTS execution_tasks (
    id SERIAL PRIMARY KEY,
    deal_id INTEGER NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    title VARCHAR(160) NOT NULL,
    owner VARCHAR(100) NOT NULL,
    due_date DATE,
    status VARCHAR(40) NOT NULL DEFAULT 'Open',
    priority VARCHAR(30) NOT NULL DEFAULT 'Medium',
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT unique_task_per_deal UNIQUE (deal_id, title)
);

INSERT INTO clients (name, sector, country, relationship_owner)
VALUES
    ('Atlas Energia Renovavel', 'Energy', 'Brazil', 'Marina Lopes'),
    ('Nexa Health Group', 'Healthcare', 'Brazil', 'Rafael Prado'),
    ('Orion Data Centers', 'Technology', 'Chile', 'Bianca Torres')
ON CONFLICT (name) DO NOTHING;

INSERT INTO bankers (name, email, role, office)
VALUES
    ('Clara Monteiro', 'clara.monteiro@dealflowib.com', 'Managing Director', 'Sao Paulo'),
    ('Thiago Araujo', 'thiago.araujo@dealflowib.com', 'Vice President', 'Sao Paulo'),
    ('Laura Kim', 'laura.kim@dealflowib.com', 'Associate', 'New York'),
    ('Pedro Sato', 'pedro.sato@dealflowib.com', 'Analyst', 'Sao Paulo')
ON CONFLICT (email) DO NOTHING;

INSERT INTO deals (
    client_id, counterparty_client_id, title, deal_type, stage,
    transaction_value, probability, expected_close_date, description
)
SELECT seller.id, buyer.id, 'Sell-side process - minority stake', 'M&A', 'Management Presentation',
       250000000.00, 65, DATE '2026-09-30',
       'Preparation of buyer materials and management meeting schedule.'
FROM clients seller
JOIN clients buyer ON buyer.name = 'Orion Data Centers'
WHERE seller.name = 'Atlas Energia Renovavel'
ON CONFLICT DO NOTHING;

INSERT INTO deals (
    client_id, counterparty_client_id, title, deal_type, stage, transaction_value,
    probability, expected_close_date, description
)
SELECT c.id, NULL, 'Acquisition financing package', 'Debt Capital Markets', 'Credit Committee',
       180000000.00, 55, DATE '2026-08-15',
       'Debt sizing, lender feedback and diligence tracker.'
FROM clients c
WHERE c.name = 'Nexa Health Group'
ON CONFLICT DO NOTHING;

INSERT INTO deals (
    client_id, counterparty_client_id, title, deal_type, stage,
    transaction_value, probability, expected_close_date, description
)
SELECT buyer.id, target.id, 'Strategic buyer outreach', 'M&A', 'Prospecting',
       320000000.00, 35, DATE '2026-11-10',
       'Buyer universe screening and teaser preparation.'
FROM clients buyer
JOIN clients target ON target.name = 'Nexa Health Group'
WHERE buyer.name = 'Orion Data Centers'
ON CONFLICT DO NOTHING;

UPDATE deals d
SET counterparty_client_id = buyer.id
FROM clients buyer
WHERE d.title = 'Sell-side process - minority stake'
  AND buyer.name = 'Orion Data Centers'
  AND d.counterparty_client_id IS NULL;

UPDATE deals d
SET counterparty_client_id = target.id
FROM clients target
WHERE d.title = 'Strategic buyer outreach'
  AND target.name = 'Nexa Health Group'
  AND d.counterparty_client_id IS NULL;

INSERT INTO deal_bankers (deal_id, banker_id, role_on_deal)
SELECT d.id, b.id, 'Senior sponsor'
FROM deals d
JOIN bankers b ON b.email = 'clara.monteiro@dealflowib.com'
WHERE d.title = 'Sell-side process - minority stake'
ON CONFLICT (deal_id, banker_id) DO NOTHING;

INSERT INTO deal_bankers (deal_id, banker_id, role_on_deal)
SELECT d.id, b.id, 'Execution lead'
FROM deals d
JOIN bankers b ON b.email = 'thiago.araujo@dealflowib.com'
WHERE d.title = 'Sell-side process - minority stake'
ON CONFLICT (deal_id, banker_id) DO NOTHING;

INSERT INTO deal_bankers (deal_id, banker_id, role_on_deal)
SELECT d.id, b.id, 'Model owner'
FROM deals d
JOIN bankers b ON b.email = 'pedro.sato@dealflowib.com'
WHERE d.title = 'Acquisition financing package'
ON CONFLICT (deal_id, banker_id) DO NOTHING;

INSERT INTO execution_tasks (deal_id, title, owner, due_date, status, priority)
SELECT d.id, 'Update buyer universe', 'Laura Kim', DATE '2026-06-20', 'Open', 'High'
FROM deals d
WHERE d.title = 'Sell-side process - minority stake'
ON CONFLICT DO NOTHING;

INSERT INTO execution_tasks (deal_id, title, owner, due_date, status, priority)
SELECT d.id, 'Refresh lender feedback tracker', 'Pedro Sato', DATE '2026-06-18', 'In Progress', 'High'
FROM deals d
WHERE d.title = 'Acquisition financing package'
ON CONFLICT DO NOTHING;

INSERT INTO execution_tasks (deal_id, title, owner, due_date, status, priority)
SELECT d.id, 'Prepare teaser draft', 'Thiago Araujo', DATE '2026-06-25', 'Open', 'Medium'
FROM deals d
WHERE d.title = 'Strategic buyer outreach'
ON CONFLICT DO NOTHING;
