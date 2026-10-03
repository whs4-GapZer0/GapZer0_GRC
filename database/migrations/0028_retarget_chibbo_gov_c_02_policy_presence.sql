-- The initial rollout used a staging instance ID.  Retarget the monthly
-- policy-presence check to the actual 치뽀컴퍼니 production instance only.
-- No other instance or control cadence is changed.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'monthly'
FROM catalog.common_controls AS common_control
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.instance_id = '033957805657'
  AND common_control.control_key = 'GOV-C-02'
  AND instance_control.frequency IS DISTINCT FROM 'monthly';
