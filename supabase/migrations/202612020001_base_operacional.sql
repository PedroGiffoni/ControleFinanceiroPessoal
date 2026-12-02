CREATE SCHEMA IF NOT EXISTS conta_certa;

CREATE TABLE IF NOT EXISTS conta_certa.base_operacional (
    id smallint PRIMARY KEY CHECK (id = 1),
    arquivo bytea
);

ALTER TABLE conta_certa.base_operacional ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON SCHEMA conta_certa FROM PUBLIC, anon, authenticated;
REVOKE ALL ON TABLE conta_certa.base_operacional FROM PUBLIC, anon, authenticated;

INSERT INTO conta_certa.base_operacional (id) VALUES (1)
ON CONFLICT (id) DO NOTHING;

CREATE ROLE conta_certa_app LOGIN;
GRANT USAGE ON SCHEMA conta_certa TO conta_certa_app;
GRANT SELECT, UPDATE ON TABLE conta_certa.base_operacional TO conta_certa_app;

CREATE POLICY base_operacional_app ON conta_certa.base_operacional
    FOR ALL TO conta_certa_app USING (id = 1) WITH CHECK (id = 1);
