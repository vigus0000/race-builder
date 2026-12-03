CREATE TABLE tracks (
    id        INTEGER PRIMARY KEY,
    slug      TEXT NOT NULL UNIQUE,
    data_json TEXT,
    -- Only the reserved track of the tests without a circuit has no data.
    CHECK ((data_json IS NULL) = (slug = '__none__'))
);

INSERT INTO tracks (slug, data_json) VALUES ('__none__', NULL);

-- Cache of simulation results (docs/contract.md section 7.2).
CREATE TABLE runs (
    id            INTEGER PRIMARY KEY,
    sim_hash      TEXT NOT NULL,
    track_id      INTEGER NOT NULL REFERENCES tracks (id),
    test_type     TEXT NOT NULL
        CHECK (test_type IN ('wind', 'straight', 'corner', 'lap')),
    fidelity      TEXT NOT NULL CHECK (fidelity IN ('full', 'fast')),
    model_version TEXT NOT NULL,
    -- Fuel mode, test parameters and track data.
    scenario_hash TEXT NOT NULL,
    result_json   TEXT NOT NULL,
    UNIQUE (sim_hash, track_id, test_type, fidelity, model_version, scenario_hash)
);
