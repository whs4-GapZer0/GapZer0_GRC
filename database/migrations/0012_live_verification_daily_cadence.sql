-- The source test plan requires these connector-backed controls to be checked
-- every day (and additionally when their provider-specific event path runs).
-- Updating the operational cadence lets the existing snapshot worker create a
-- new immutable evidence version once each due daily cycle; it does not run a
-- provider query from a page read.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS common_control
WHERE common_control.id = instance_control.common_control_id
  AND common_control.control_key IN (
      'SCF-C-01',
      'SNS-C-01',
      'IAM-C-01',
      'IAM-C-02',
      'IAM-E-01',
      'IAM-E-02',
      'APP-E-01'
  );
