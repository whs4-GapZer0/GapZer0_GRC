-- The earlier connector-only default used a generic daily cadence for several
-- unrelated controls.  The published Test & Review plan is item-specific:
-- manual, event-driven, periodic, and multi-trigger controls must retain
-- their own cadence when an Instance is provisioned or when an existing
-- Instance is reconciled.  This migration is intentionally a canonical
-- alignment to the approved plan, rather than a best-effort promotion of only
-- `ad_hoc` rows.
WITH published_control_cadences (control_key, frequency) AS (
    VALUES
        ('SCF-C-01', 'daily'), ('SCF-C-02', 'daily'),
        ('HRS-C-01', 'monthly'), ('HRS-C-02', 'annual'), ('HRS-C-03', 'annual'),
        ('AST-C-01', 'quarterly'), ('AST-C-02', 'monthly'), ('AST-C-03', 'semiannual'),
        ('AST-C-04', 'annual'), ('AST-C-05', 'semiannual'), ('AST-C-06', 'monthly'),
        ('AST-C-07', 'semiannual'), ('AST-E-01', 'monthly'), ('AST-E-02', 'semiannual'),
        ('APP-E-01', 'daily'), ('SNS-C-01', 'daily'),
        ('CON-C-01', 'daily'),
        ('INF-C-01', 'weekly'), ('INF-E-01', 'daily'),
        ('ISA-C-01', 'quarterly'), ('ISA-C-02', 'ad_hoc'), ('ISA-C-03', 'ad_hoc'),
        ('ISA-C-04', 'monthly'), ('ISA-C-05', 'annual'),
        ('IEM-C-01', 'daily'), ('IEM-C-02', 'event_driven'), ('IEM-C-03', 'ad_hoc'),
        ('IEM-C-04', 'daily'), ('IEM-C-05', 'daily'), ('IEM-C-06', 'daily'), ('IEM-C-07', 'daily'),
        ('IEM-C-08', 'ad_hoc'), ('IEM-C-09', 'ad_hoc'), ('IEM-C-10', 'ad_hoc'),
        ('IEM-C-11', 'ad_hoc'), ('IEM-C-12', 'ad_hoc'), ('IEM-C-13', 'ad_hoc'),
        ('IEM-C-14', 'ad_hoc'), ('IEM-C-15', 'ad_hoc'), ('IEM-C-16', 'ad_hoc'),
        ('IEM-C-17', 'ad_hoc'), ('IEM-C-18', 'ad_hoc'),
        ('IEM-E-01', 'monthly'), ('IEM-E-02', 'ad_hoc'), ('IEM-E-03', 'ad_hoc'), ('IEM-E-04', 'ad_hoc'),
        ('SUP-C-01', 'semiannual'), ('SUP-C-02', 'event_driven'), ('SUP-C-03', 'event_driven'),
        ('SUP-C-04', 'event_driven'), ('SUP-C-05', 'daily'), ('SUP-C-06', 'monthly'),
        ('SUP-C-07', 'event_driven'),
        ('TVM-C-01', 'daily'), ('TVM-C-02', 'daily'), ('TVM-C-03', 'ad_hoc'),
        ('TVM-C-04', 'ad_hoc'), ('TVM-C-05', 'ad_hoc'), ('TVM-C-06', 'ad_hoc'),
        ('TVM-E-01', 'ad_hoc'), ('TVM-E-02', 'ad_hoc'), ('TVM-E-03', 'event_driven'), ('TVM-E-04', 'ad_hoc'),
        ('PHY-C-01', 'quarterly'), ('PHY-C-02', 'monthly'), ('PHY-C-03', 'quarterly'), ('PHY-L-01', 'quarterly')
)
UPDATE grc.instance_controls AS instance_control
SET frequency = cadence.frequency
FROM catalog.common_controls AS common_control
JOIN published_control_cadences AS cadence ON cadence.control_key = common_control.control_key
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.frequency IS DISTINCT FROM cadence.frequency;
