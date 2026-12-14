PRAGMA foreign_keys = ON;

CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE jurisdictions (
    jurisdiction_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    level TEXT NOT NULL,
    parent_jurisdiction_id TEXT REFERENCES jurisdictions(jurisdiction_id),
    iso_code TEXT
);

CREATE TABLE sources (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_owner TEXT NOT NULL,
    source_url_or_location TEXT NOT NULL,
    source_type TEXT NOT NULL,
    jurisdiction_id TEXT NOT NULL REFERENCES jurisdictions(jurisdiction_id),
    acquisition_date TEXT,
    publication_date TEXT,
    license_or_rights_status TEXT NOT NULL,
    terms_of_use TEXT,
    attribution_requirements TEXT,
    reuse_restrictions TEXT NOT NULL DEFAULT '[]',
    redistribution_restrictions TEXT NOT NULL DEFAULT '[]',
    commercial_use_status TEXT NOT NULL DEFAULT 'UNKNOWN',
    verification_status TEXT NOT NULL,
    reviewer TEXT,
    supporting_evidence TEXT NOT NULL DEFAULT '[]',
    content_hash TEXT,
    original_filename TEXT,
    original_preserved INTEGER NOT NULL DEFAULT 1 CHECK (original_preserved = 1)
);

CREATE TABLE evidence (
    evidence_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES sources(source_id),
    source_reference TEXT NOT NULL,
    original_source_reference TEXT NOT NULL,
    document_hash TEXT NOT NULL,
    page_or_article_location TEXT,
    extracted_text_reference TEXT,
    acquisition_timestamp TEXT NOT NULL,
    source_version TEXT,
    evidence_verification_status TEXT NOT NULL,
    conflicting_evidence TEXT NOT NULL DEFAULT '[]',
    human_review_status TEXT NOT NULL
);

CREATE TABLE legal_instruments (
    instrument_id TEXT PRIMARY KEY,
    jurisdiction_id TEXT NOT NULL REFERENCES jurisdictions(jurisdiction_id),
    instrument_type TEXT NOT NULL,
    title TEXT NOT NULL,
    original_identifiers TEXT NOT NULL DEFAULT '{}',
    source_ids TEXT NOT NULL DEFAULT '[]',
    language TEXT NOT NULL,
    enactment_date TEXT,
    publication_date TEXT,
    effective_date TEXT,
    commencement_date TEXT,
    end_of_effect TEXT,
    repeal_date TEXT,
    recording_date TEXT,
    source_acquisition_date TEXT,
    original_text_reference TEXT,
    repealed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE legal_provisions (
    provision_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL REFERENCES legal_instruments(instrument_id),
    provision_label TEXT NOT NULL,
    provision_number TEXT,
    provision_type TEXT NOT NULL,
    container TEXT,
    scope TEXT,
    original_text_reference TEXT,
    source_ids TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE instrument_versions (
    version_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL REFERENCES legal_instruments(instrument_id),
    original_text TEXT NOT NULL,
    normalized_text TEXT,
    legal_start TEXT,
    legal_end TEXT,
    legal_start_inclusive INTEGER NOT NULL DEFAULT 1,
    legal_end_inclusive INTEGER NOT NULL DEFAULT 0,
    legal_start_knowledge TEXT NOT NULL,
    legal_end_knowledge TEXT NOT NULL,
    transaction_recorded_at TEXT NOT NULL,
    transaction_superseded_at TEXT,
    source_id TEXT NOT NULL REFERENCES sources(source_id),
    evidence_ids TEXT NOT NULL DEFAULT '[]',
    content_hash TEXT,
    correction_of_version_id TEXT REFERENCES instrument_versions(version_id),
    unknown_fields TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE provision_versions (
    version_id TEXT PRIMARY KEY,
    provision_id TEXT NOT NULL REFERENCES legal_provisions(provision_id),
    original_text TEXT NOT NULL,
    normalized_text TEXT,
    legal_start TEXT,
    legal_end TEXT,
    legal_start_inclusive INTEGER NOT NULL DEFAULT 1,
    legal_end_inclusive INTEGER NOT NULL DEFAULT 0,
    legal_start_knowledge TEXT NOT NULL,
    legal_end_knowledge TEXT NOT NULL,
    legal_start_precision TEXT,
    legal_start_uncertainty TEXT,
    legal_start_original_text TEXT,
    legal_end_precision TEXT,
    legal_end_uncertainty TEXT,
    legal_end_original_text TEXT,
    transaction_recorded_at TEXT NOT NULL,
    transaction_superseded_at TEXT,
    source_id TEXT NOT NULL REFERENCES sources(source_id),
    evidence_ids TEXT NOT NULL DEFAULT '[]',
    content_hash TEXT,
    correction_of_version_id TEXT REFERENCES provision_versions(version_id),
    unknown_fields TEXT NOT NULL DEFAULT '[]',
    variant_kind TEXT NOT NULL DEFAULT 'RETAIN_INDEFINITE',
    repealed INTEGER NOT NULL DEFAULT 0,
    repeal_text TEXT
);

CREATE TABLE amendment_instruments (
    amendment_id TEXT PRIMARY KEY,
    jurisdiction_id TEXT NOT NULL REFERENCES jurisdictions(jurisdiction_id),
    title TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources(source_id),
    amendment_type TEXT NOT NULL,
    enactment_date TEXT,
    publication_date TEXT,
    effective_date TEXT,
    evidence_ids TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE amendment_operations (
    operation_id TEXT PRIMARY KEY,
    operation_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    source_amendment_id TEXT NOT NULL REFERENCES amendment_instruments(amendment_id),
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    effective_date TEXT,
    effective_knowledge TEXT NOT NULL,
    effective_precision TEXT,
    effective_uncertainty TEXT,
    effective_original_text TEXT,
    original_text_reference TEXT,
    resulting_text_reference TEXT,
    execution_status TEXT NOT NULL,
    validation_status TEXT NOT NULL,
    conflict_status TEXT NOT NULL,
    reversibility TEXT NOT NULL,
    corrects_operation_id TEXT REFERENCES amendment_operations(operation_id),
    correction_relationship TEXT,
    legal_order INTEGER NOT NULL DEFAULT 0,
    old_text TEXT,
    new_text TEXT,
    insert_text TEXT,
    delete_text TEXT,
    repeal_text TEXT,
    new_provision_number TEXT,
    new_container TEXT,
    new_scope TEXT,
    new_effective_date TEXT,
    new_effective_knowledge TEXT,
    new_effective_precision TEXT,
    new_effective_uncertainty TEXT,
    new_effective_original_text TEXT,
    payload TEXT NOT NULL DEFAULT '{}',
    evidence_ids TEXT NOT NULL DEFAULT '[]',
    recorded_at TEXT,
    slot_address TEXT,
    address_source TEXT
);

CREATE TABLE repeal_events (
    event_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    repeal_date TEXT,
    repeal_knowledge TEXT NOT NULL,
    partial INTEGER NOT NULL,
    affected_text_reference TEXT,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    source_amendment_id TEXT NOT NULL
);

CREATE TABLE commencement_events (
    event_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    commencement_date TEXT,
    commencement_knowledge TEXT NOT NULL,
    condition TEXT,
    unknown_date INTEGER NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    source_amendment_id TEXT NOT NULL,
    recorded_at TEXT,
    commencement_lower TEXT,
    commencement_upper TEXT,
    precision_kind TEXT,
    commencement_date_json TEXT
);

CREATE TABLE condition_fulfillments (
    fulfillment_id TEXT PRIMARY KEY,
    condition_event_id TEXT NOT NULL REFERENCES commencement_events(event_id),
    fulfilled_at_json TEXT NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    source_amendment_id TEXT,
    recorded_at TEXT
);

CREATE TABLE transitional_provisions (
    transitional_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL REFERENCES legal_instruments(instrument_id),
    provision_id TEXT,
    original_text TEXT NOT NULL,
    applies_to TEXT NOT NULL,
    start_date TEXT,
    start_knowledge TEXT NOT NULL,
    end_date TEXT,
    end_knowledge TEXT NOT NULL,
    unknown_end INTEGER NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id)
);

CREATE TABLE legal_citations (
    citation_id TEXT PRIMARY KEY,
    source_provision_id TEXT NOT NULL,
    target_provision_id TEXT,
    target_instrument_id TEXT,
    citation_text TEXT NOT NULL,
    citation_type TEXT NOT NULL,
    resolution_status TEXT NOT NULL,
    evidence_id TEXT REFERENCES evidence(evidence_id)
);

CREATE TABLE audit_records (
    audit_id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '{}',
    tenant_id TEXT
);

CREATE INDEX idx_provision_versions_provision ON provision_versions(provision_id);
CREATE INDEX idx_provision_versions_transaction ON provision_versions(transaction_recorded_at, transaction_superseded_at);
CREATE INDEX idx_provision_versions_legal ON provision_versions(legal_start, legal_end);
CREATE INDEX idx_amendment_operations_target ON amendment_operations(target_id);
CREATE INDEX idx_amendment_operations_effective ON amendment_operations(effective_date, legal_order);
CREATE INDEX idx_audit_target ON audit_records(target_id, occurred_at);
CREATE INDEX idx_commencement_events_target_recorded
    ON commencement_events(target_id, recorded_at, event_id);
CREATE INDEX idx_commencement_events_recorded
    ON commencement_events(recorded_at, event_id);
CREATE INDEX idx_condition_fulfillments_event_recorded
    ON condition_fulfillments(condition_event_id, recorded_at);

CREATE TRIGGER provision_versions_append_only_update BEFORE UPDATE ON provision_versions BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER provision_versions_append_only_delete BEFORE DELETE ON provision_versions BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER instrument_versions_append_only_update BEFORE UPDATE ON instrument_versions BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER instrument_versions_append_only_delete BEFORE DELETE ON instrument_versions BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER amendment_operations_append_only_update BEFORE UPDATE ON amendment_operations BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER amendment_operations_append_only_delete BEFORE DELETE ON amendment_operations BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER audit_records_append_only_update BEFORE UPDATE ON audit_records BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER audit_records_append_only_delete BEFORE DELETE ON audit_records BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER condition_fulfillments_append_only_update BEFORE UPDATE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER condition_fulfillments_append_only_delete BEFORE DELETE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END;

INSERT INTO schema_migrations(version, name, applied_at) VALUES (1, '001_initial', datetime('now'));
