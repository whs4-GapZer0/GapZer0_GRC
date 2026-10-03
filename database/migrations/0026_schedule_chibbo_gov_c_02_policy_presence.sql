-- GOV-C-02 for 치뽀컴퍼니 is an instance-scoped Google Drive document-presence
-- check.  Other legal entities are intentionally excluded: their policy
-- documents cannot attest to this configured Drive evidence file.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'monthly'
FROM catalog.common_controls AS common_control
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.instance_id = '031662278927'
  AND common_control.control_key = 'GOV-C-02'
  AND instance_control.frequency IS DISTINCT FROM 'monthly';
