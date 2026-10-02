-- Instance controls are provisioned after the catalog migrations and therefore
-- retain the table's general-purpose `ad_hoc` default. The published Test &
-- Review dashboard already declares a concrete cadence for the connector
-- controls below, so promote only still-defaulted rows. An administrator's
-- explicit monthly/annual/etc. cadence remains untouched.
UPDATE grc.instance_controls AS instance_control
SET frequency = CASE common_control.control_key
    WHEN 'PHY-C-01' THEN 'quarterly'
    ELSE 'daily'
END
FROM catalog.common_controls AS common_control
WHERE common_control.id = instance_control.common_control_id
  AND instance_control.frequency = 'ad_hoc'
  AND common_control.control_key IN (
      'CON-C-01',
      'INF-C-01',
      'IEM-C-01',
      'IEM-C-05',
      'IEM-C-06',
      'IEM-C-07',
      'PHY-C-01',
      'TVM-C-01',
      'SUP-C-02',
      'SUP-C-06',
      'SUP-E-04'
  );

-- The instance-provisioning API writes through this updatable view. Expose
-- the persisted cadence so a new Instance can store the same default cadence
-- rather than silently falling back to the table's generic `ad_hoc` default.
CREATE OR REPLACE VIEW workflow_api.grc_instance_controls AS
SELECT id, instance_id, common_control_id, owner_id, created_at, frequency
FROM grc.instance_controls;
