-- AST-C-07 for 치뽀컴퍼니 is an instance-scoped Google Drive device-return
-- ledger check.  Do not change any other instance's hardware lifecycle plan.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS common_control
WHERE instance_control.common_control_id = common_control.id
  AND instance_control.instance_id = '031662278927'
  AND common_control.control_key = 'AST-C-07'
  AND instance_control.frequency IS DISTINCT FROM 'daily';
