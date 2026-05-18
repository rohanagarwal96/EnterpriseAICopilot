-- Paperless-ngx schema seed for local development
-- Tables mirror the paperless-ngx Django ORM schema (key tables only)

CREATE TABLE IF NOT EXISTS documents_correspondent (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(128) NOT NULL UNIQUE,
    slug        VARCHAR(128) NOT NULL UNIQUE,
    match       VARCHAR(256) NOT NULL DEFAULT '',
    matching_algorithm SMALLINT NOT NULL DEFAULT 0,
    is_insensitive BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS documents_documenttype (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(128) NOT NULL UNIQUE,
    slug        VARCHAR(128) NOT NULL UNIQUE,
    match       VARCHAR(256) NOT NULL DEFAULT '',
    matching_algorithm SMALLINT NOT NULL DEFAULT 0,
    is_insensitive BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS documents_tag (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE,
    slug        VARCHAR(100) NOT NULL UNIQUE,
    colour      SMALLINT NOT NULL DEFAULT 1,
    match       VARCHAR(256) NOT NULL DEFAULT '',
    matching_algorithm SMALLINT NOT NULL DEFAULT 0,
    is_insensitive BOOLEAN NOT NULL DEFAULT TRUE,
    is_inbox_tag BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS documents_document (
    id              SERIAL PRIMARY KEY,
    correspondent_id INTEGER REFERENCES documents_correspondent(id) ON DELETE SET NULL,
    document_type_id INTEGER REFERENCES documents_documenttype(id) ON DELETE SET NULL,
    title           VARCHAR(128) NOT NULL DEFAULT '',
    content         TEXT NOT NULL DEFAULT '',
    mime_type       VARCHAR(256) NOT NULL DEFAULT 'application/pdf',
    checksum        VARCHAR(32),
    created         TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    modified        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    added           TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    filename        VARCHAR(1024),
    archive_checksum VARCHAR(32),
    original_filename VARCHAR(1024),
    archive_filename  VARCHAR(1024)
);

CREATE TABLE IF NOT EXISTS documents_document_tags (
    id          SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents_document(id) ON DELETE CASCADE,
    tag_id      INTEGER NOT NULL REFERENCES documents_tag(id) ON DELETE CASCADE,
    UNIQUE (document_id, tag_id)
);

-- Sample data
INSERT INTO documents_correspondent (name, slug) VALUES
    ('Acme Corp',      'acme-corp'),
    ('City Council',   'city-council'),
    ('Internal HR',    'internal-hr'),
    ('Tax Authority',  'tax-authority'),
    ('Utility Co',     'utility-co')
ON CONFLICT DO NOTHING;

INSERT INTO documents_documenttype (name, slug) VALUES
    ('Invoice',        'invoice'),
    ('Contract',       'contract'),
    ('Report',         'report'),
    ('Letter',         'letter'),
    ('Receipt',        'receipt')
ON CONFLICT DO NOTHING;

INSERT INTO documents_tag (name, slug, colour) VALUES
    ('inbox',          'inbox',          1),
    ('invoices',       'invoices',       2),
    ('contracts',      'contracts',      3),
    ('important',      'important',      4),
    ('2024',           '2024',           5),
    ('2025',           '2025',           6),
    ('archived',       'archived',       7)
ON CONFLICT DO NOTHING;

INSERT INTO documents_document (correspondent_id, document_type_id, title, content, created) VALUES
    (1, 1, 'Acme Invoice Jan 2025',    'Invoice #1001 for services rendered in January 2025. Total: $4,500.00', '2025-01-15 09:00:00+00'),
    (1, 1, 'Acme Invoice Feb 2025',    'Invoice #1002 for services rendered in February 2025. Total: $4,500.00', '2025-02-15 09:00:00+00'),
    (2, 4, 'City Planning Letter',     'Letter regarding zoning application ref CZ-2025-042.', '2025-02-01 10:00:00+00'),
    (3, 3, 'Q1 HR Report 2025',        'Summary of hiring activity and headcount for Q1 2025.', '2025-04-05 08:30:00+00'),
    (4, 1, 'Tax Filing Confirmation',  'Confirmation of annual tax filing for fiscal year 2024.', '2025-03-31 12:00:00+00'),
    (5, 5, 'Electric Bill March 2025', 'Monthly electricity bill for March 2025. Amount due: $212.40', '2025-03-10 07:00:00+00'),
    (5, 5, 'Electric Bill April 2025', 'Monthly electricity bill for April 2025. Amount due: $198.75', '2025-04-10 07:00:00+00'),
    (1, 2, 'Service Agreement 2025',   'Annual service agreement between Acme Corp and client. Valid Jan–Dec 2025.', '2025-01-01 00:00:00+00'),
    (3, 4, 'Onboarding Welcome Letter','Welcome letter issued to new hire starting 2025-03-03.', '2025-03-03 09:00:00+00'),
    (4, 3, 'VAT Return Q4 2024',       'Value-added tax return for Q4 2024. Refund amount: $340.00', '2025-01-20 11:00:00+00');

INSERT INTO documents_document_tags (document_id, tag_id)
SELECT d.id, t.id FROM documents_document d, documents_tag t
WHERE (d.title LIKE '%Invoice%' AND t.name = 'invoices')
   OR (d.title LIKE '%Invoice%' AND t.name = '2025')
   OR (d.title LIKE '%Contract%' OR d.title LIKE '%Agreement%') AND t.name = 'contracts'
   OR (d.title LIKE '%Tax%' OR d.title LIKE '%VAT%') AND t.name = 'important'
   OR (d.title LIKE '%Bill%') AND t.name = '2025'
ON CONFLICT DO NOTHING;
