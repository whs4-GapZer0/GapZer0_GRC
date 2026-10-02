-- Keep the already released 0022 revision immutable.  These records were
-- either omitted from its first published map (IAM) or promoted to an old
-- generic connector cadence by 0021 (SUP-E-04).  Reconcile both existing
-- rows to the same item-level values that new Instance provisioning uses.
WITH published_cadence_followups (control_key, frequency) AS (
    VALUES
        ('IAM-C-01', 'daily'),
        ('IAM-C-02', 'daily'),
        ('IAM-E-01', 'daily'),
        ('IAM-E-02', 'daily'),
        ('SUP-E-04', 'ad_hoc')
)
UPDATE grc.instance_controls AS instance_control
SET frequency = cadence.frequency
FROM catalog.common_controls AS common_control
JOIN published_cadence_followups AS cadence ON cadence.control_key = common_control.control_key
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.frequency IS DISTINCT FROM cadence.frequency;
