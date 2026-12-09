PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS domains (
    id INTEGER PRIMARY KEY,
    hostname TEXT NOT NULL UNIQUE COLLATE NOCASE,
    authorized_at INTEGER NOT NULL CHECK (authorized_at > 0),
    publish_approved_at INTEGER CHECK (publish_approved_at >= authorized_at)
) STRICT;

CREATE TABLE IF NOT EXISTS ssl_checks (
    id INTEGER PRIMARY KEY,
    domain_id INTEGER NOT NULL REFERENCES domains(id) ON DELETE CASCADE,
    checked_at INTEGER NOT NULL CHECK (checked_at > 0),
    expires_at INTEGER NOT NULL CHECK (expires_at > checked_at),
    approved_at INTEGER CHECK (approved_at >= checked_at),
    status TEXT NOT NULL CHECK (status IN ('complete', 'partial', 'error')),
    tls_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (tls_status IN ('valid', 'expired', 'untrusted', 'unavailable', 'unknown')),
    tls_issuer TEXT,
    tls_not_before INTEGER,
    tls_not_after INTEGER CHECK (tls_not_before IS NULL OR tls_not_after > tls_not_before),
    dns_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (dns_status IN ('resolved', 'not_resolved', 'unknown')),
    dns_json TEXT CHECK (dns_json IS NULL OR json_valid(dns_json)),
    whois_json TEXT CHECK (whois_json IS NULL OR json_valid(whois_json)),
    registration_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (registration_status IN ('registered', 'unregistered', 'unknown')),
    registration_source TEXT NOT NULL DEFAULT 'unknown'
        CHECK (registration_source IN ('registry', 'other', 'unknown')),
    observed_ip TEXT,
    asn_number INTEGER CHECK (asn_number BETWEEN 0 AND 4294967295),
    asn_name TEXT,
    ttfb_ms INTEGER CHECK (ttfb_ms >= 0),
    ttfb_region TEXT,
    risk_score INTEGER CHECK (risk_score BETWEEN 0 AND 100),
    risk_model TEXT,
    cdn_review TEXT NOT NULL DEFAULT 'unknown'
        CHECK (cdn_review IN ('unknown', 'owner_confirmed_direct', 'owner_confirmed_managed')),
    public_summary TEXT NOT NULL DEFAULT '',
    CHECK (risk_score IS NULL OR length(trim(coalesce(risk_model, ''))) > 0)
) STRICT;

CREATE INDEX IF NOT EXISTS ssl_checks_latest ON ssl_checks (domain_id, checked_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ssl_checks_expiry ON ssl_checks (expires_at);
