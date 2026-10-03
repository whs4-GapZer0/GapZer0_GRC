-- IAM-L-01 (Wazuh agent, FIM and package collection health) has a live
-- collector but was provisioned with the generic `ad_hoc` default, so the
-- snapshot worker never selected it and its Test & Review stayed untested.
-- Collect it daily, like SCF-C-02 which reads the same Wazuh manager.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS control
WHERE instance_control.common_control_id = control.id
  AND control.control_key = 'IAM-L-01'
  AND instance_control.frequency IS DISTINCT FROM 'daily';
