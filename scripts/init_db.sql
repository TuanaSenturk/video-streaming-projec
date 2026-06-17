-- Bu dosya yalnızca bilgi amaçlıdır.
-- Tablolar uygulama açılışında SQLAlchemy tarafından OTOMATİK oluşturulur
-- (app/database.py -> init_db). Bu SQL'i elle çalıştırmanıza gerek yoktur;
-- tablo şemasını incelemek isteyenler için referans olarak bırakılmıştır.

CREATE TABLE IF NOT EXISTS stream_sessions (
    id               SERIAL PRIMARY KEY,
    name             VARCHAR(255) NOT NULL,
    source           VARCHAR(50)  DEFAULT 'webrtc',
    status           VARCHAR(50)  DEFAULT 'active',
    kvs_stream_name  VARCHAR(255),
    started_at       TIMESTAMPTZ  DEFAULT now(),
    ended_at         TIMESTAMPTZ,
    frames_processed INTEGER      DEFAULT 0,
    labels_detected  INTEGER      DEFAULT 0
);

CREATE TABLE IF NOT EXISTS detection_results (
    id           SERIAL PRIMARY KEY,
    session_id   INTEGER NOT NULL REFERENCES stream_sessions(id) ON DELETE CASCADE,
    label        VARCHAR(255) NOT NULL,
    confidence   DOUBLE PRECISION NOT NULL,
    parents      TEXT,
    frame_index  INTEGER DEFAULT 0,
    detected_at  TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_detection_results_session_id ON detection_results(session_id);
CREATE INDEX IF NOT EXISTS ix_detection_results_label      ON detection_results(label);
