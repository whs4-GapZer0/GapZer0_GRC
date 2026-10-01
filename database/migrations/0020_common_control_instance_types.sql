-- Which Common Controls apply to each Instance Type.
--
-- A new Instance is provisioned only with the published controls mapped to its
-- type. The mapping was reviewed control by control in
-- docs/instance-type-applicable-controls-draft.csv (legal entity = 법인,
-- service = 서비스, system = 시스템); a control may apply to more than one type.
-- Per-instance exceptions still belong in grc.applicability_decisions.
CREATE TABLE IF NOT EXISTS catalog.common_control_instance_types (
    common_control_id text NOT NULL REFERENCES catalog.common_controls(id),
    instance_type text NOT NULL CHECK (instance_type IN ('legal_entity', 'service', 'system')),
    PRIMARY KEY (common_control_id, instance_type)
);

-- Generated from the CSV: 133 rows (legal_entity 74, service 24, system 35).
INSERT INTO catalog.common_control_instance_types (common_control_id, instance_type)
SELECT control.id, mapping.instance_type
FROM (VALUES
    ('GOV-C-01', 'legal_entity'),
    ('GOV-C-02', 'legal_entity'),
    ('GOV-C-03', 'legal_entity'),
    ('GOV-C-04', 'legal_entity'),
    ('GOV-C-05', 'legal_entity'),
    ('GOV-C-06', 'legal_entity'),
    ('GOV-C-07', 'legal_entity'),
    ('GOV-C-08', 'legal_entity'),
    ('GOV-C-09', 'legal_entity'),
    ('GOV-C-10', 'legal_entity'),
    ('GOV-C-11', 'legal_entity'),
    ('GOV-E-01', 'legal_entity'),
    ('GOV-E-02', 'legal_entity'),
    ('GOV-E-03', 'legal_entity'),
    ('GOV-E-04', 'legal_entity'),
    ('GOV-E-05', 'legal_entity'),
    ('GOV-E-06', 'legal_entity'),
    ('AST-C-01', 'legal_entity'),
    ('AST-C-02', 'legal_entity'),
    ('AST-C-03', 'legal_entity'),
    ('AST-C-04', 'legal_entity'),
    ('AST-C-05', 'legal_entity'),
    ('AST-C-05', 'service'),
    ('AST-C-06', 'system'),
    ('AST-C-07', 'system'),
    ('AST-E-01', 'system'),
    ('AST-E-02', 'service'),
    ('AST-E-02', 'system'),
    ('CON-C-01', 'system'),
    ('CON-C-02', 'system'),
    ('CON-C-03', 'system'),
    ('CON-C-04', 'legal_entity'),
    ('CON-C-05', 'legal_entity'),
    ('CON-C-06', 'service'),
    ('CON-C-07', 'system'),
    ('CON-C-08', 'service'),
    ('CON-C-08', 'system'),
    ('CON-E-01', 'legal_entity'),
    ('CON-E-02', 'system'),
    ('CON-E-03', 'legal_entity'),
    ('HRS-C-01', 'legal_entity'),
    ('HRS-C-02', 'legal_entity'),
    ('HRS-C-03', 'legal_entity'),
    ('IAM-C-01', 'service'),
    ('IAM-C-01', 'system'),
    ('IAM-C-02', 'service'),
    ('IAM-C-02', 'system'),
    ('IAM-C-03', 'service'),
    ('IAM-C-03', 'system'),
    ('IAM-E-01', 'service'),
    ('IAM-E-01', 'system'),
    ('IAM-E-02', 'system'),
    ('IAM-L-01', 'service'),
    ('INF-C-01', 'legal_entity'),
    ('INF-C-01', 'system'),
    ('INF-E-01', 'system'),
    ('INF-E-02', 'service'),
    ('INF-E-02', 'system'),
    ('INF-L-01', 'service'),
    ('INF-L-02', 'service'),
    ('INF-L-03', 'service'),
    ('ISA-C-01', 'legal_entity'),
    ('ISA-C-02', 'legal_entity'),
    ('ISA-C-03', 'legal_entity'),
    ('ISA-C-04', 'legal_entity'),
    ('ISA-C-05', 'legal_entity'),
    ('IEM-C-01', 'system'),
    ('IEM-C-02', 'legal_entity'),
    ('IEM-C-03', 'system'),
    ('IEM-C-04', 'system'),
    ('IEM-C-05', 'system'),
    ('IEM-C-06', 'system'),
    ('IEM-C-07', 'system'),
    ('IEM-C-08', 'legal_entity'),
    ('IEM-C-09', 'legal_entity'),
    ('IEM-C-10', 'legal_entity'),
    ('IEM-C-11', 'legal_entity'),
    ('IEM-C-12', 'legal_entity'),
    ('IEM-C-13', 'legal_entity'),
    ('IEM-C-14', 'legal_entity'),
    ('IEM-C-15', 'legal_entity'),
    ('IEM-C-16', 'legal_entity'),
    ('IEM-C-17', 'legal_entity'),
    ('IEM-C-18', 'system'),
    ('IEM-E-01', 'legal_entity'),
    ('IEM-E-02', 'legal_entity'),
    ('IEM-E-03', 'legal_entity'),
    ('IEM-E-04', 'system'),
    ('LCM-E-01', 'legal_entity'),
    ('LCM-L-01', 'service'),
    ('LCM-L-02', 'service'),
    ('LCM-L-03', 'service'),
    ('LCM-L-04', 'service'),
    ('LCM-L-05', 'service'),
    ('LCM-L-06', 'service'),
    ('LCM-L-07', 'service'),
    ('LCM-L-08', 'service'),
    ('LCM-L-09', 'service'),
    ('PHY-C-01', 'legal_entity'),
    ('PHY-C-02', 'legal_entity'),
    ('PHY-C-03', 'legal_entity'),
    ('PHY-L-01', 'legal_entity'),
    ('PHY-L-01', 'service'),
    ('APP-E-01', 'system'),
    ('SCF-C-01', 'system'),
    ('SCF-C-02', 'system'),
    ('SUP-C-01', 'system'),
    ('SUP-C-02', 'legal_entity'),
    ('SUP-C-03', 'legal_entity'),
    ('SUP-C-04', 'legal_entity'),
    ('SUP-C-05', 'legal_entity'),
    ('SUP-C-06', 'legal_entity'),
    ('SUP-C-07', 'legal_entity'),
    ('SUP-C-08', 'legal_entity'),
    ('SUP-E-01', 'legal_entity'),
    ('SUP-E-02', 'legal_entity'),
    ('SUP-E-03', 'legal_entity'),
    ('SUP-E-04', 'legal_entity'),
    ('SUP-E-05', 'legal_entity'),
    ('SUP-L-01', 'legal_entity'),
    ('SUP-L-01', 'service'),
    ('SNS-C-01', 'system'),
    ('TVM-C-01', 'system'),
    ('TVM-C-02', 'legal_entity'),
    ('TVM-C-03', 'legal_entity'),
    ('TVM-C-04', 'legal_entity'),
    ('TVM-C-05', 'legal_entity'),
    ('TVM-C-06', 'legal_entity'),
    ('TVM-C-06', 'system'),
    ('TVM-E-01', 'legal_entity'),
    ('TVM-E-02', 'legal_entity'),
    ('TVM-E-03', 'system'),
    ('TVM-E-04', 'system')
) AS mapping (control_key, instance_type)
JOIN catalog.common_controls AS control ON control.control_key = mapping.control_key
ON CONFLICT DO NOTHING;

-- Fail the migration rather than silently provisioning a partial catalog when
-- a mapped control key is missing from the catalog.
DO $$
DECLARE
    mapped integer;
BEGIN
    SELECT count(DISTINCT (control.control_key, mapping.instance_type))
    INTO mapped
    FROM catalog.common_control_instance_types AS mapping
    JOIN catalog.common_controls AS control ON control.id = mapping.common_control_id;
    IF mapped <> 133 THEN
        RAISE EXCEPTION 'common_control_instance_types: expected 133 mapped control/type pairs, found %', mapped;
    END IF;
END $$;

-- The instance workflow reads through workflow_api views.
CREATE OR REPLACE VIEW workflow_api.grc_common_control_instance_types AS
SELECT common_control_id, instance_type FROM catalog.common_control_instance_types;
