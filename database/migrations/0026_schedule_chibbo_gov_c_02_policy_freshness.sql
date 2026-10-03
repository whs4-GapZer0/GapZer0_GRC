-- GOV-C-02 for 치뽀컴퍼니 is an instance-scoped Google Drive document-freshness
-- check. Keep other legal entities out of scope: their policy documents are
-- not evidence for this specific Drive file.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'monthly'
FROM catalog.common_controls AS common_control
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.instance_id = '031662278927'
  AND common_control.control_key = 'GOV-C-02'
  AND instance_control.frequency IS DISTINCT FROM 'monthly';
