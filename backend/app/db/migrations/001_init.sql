CREATE TABLE players (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE cars (
    id        INTEGER PRIMARY KEY,
    player_id INTEGER NOT NULL REFERENCES players (id),
    name      TEXT NOT NULL
);

CREATE INDEX cars_player_id ON cars (player_id);

CREATE TABLE car_versions (
    id             INTEGER PRIMARY KEY,
    car_id         INTEGER NOT NULL REFERENCES cars (id),
    version        INTEGER NOT NULL,
    schema_version INTEGER NOT NULL,
    spec_json      TEXT NOT NULL,
    spec_hash      TEXT NOT NULL,
    UNIQUE (car_id, version)
);

-- car_versions is append-only.
CREATE TRIGGER car_versions_no_update
BEFORE UPDATE ON car_versions
BEGIN
    SELECT RAISE(ABORT, 'car_versions is append-only');
END;

CREATE TRIGGER car_versions_no_delete
BEFORE DELETE ON car_versions
BEGIN
    SELECT RAISE(ABORT, 'car_versions is append-only');
END;

-- REPLACE removes the old row without firing delete triggers, so block the insert.
CREATE TRIGGER car_versions_no_replace
BEFORE INSERT ON car_versions
WHEN EXISTS (
    SELECT 1 FROM car_versions
    WHERE id = NEW.id OR (car_id = NEW.car_id AND version = NEW.version)
)
BEGIN
    SELECT RAISE(ABORT, 'car_versions is append-only');
END;

CREATE TABLE calibration (
    id     INTEGER PRIMARY KEY,
    key    TEXT NOT NULL UNIQUE,
    value  REAL NOT NULL,
    unit   TEXT NOT NULL,
    -- 32, 9, 10, 13: space, tab, line feed, carriage return.
    source TEXT NOT NULL CHECK (length(trim(source, char(32, 9, 10, 13))) > 0)
);

CREATE TABLE parts_catalog (
    key       TEXT NOT NULL PRIMARY KEY,
    min_value REAL,
    max_value REAL,
    cost      REAL NOT NULL CHECK (cost >= 0),
    CHECK ((min_value IS NULL) = (max_value IS NULL)),
    CHECK (min_value IS NULL OR min_value <= max_value)
);
