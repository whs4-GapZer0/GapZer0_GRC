-- SUP-C-02 (Dependency-Track component/vulnerability status) and SUP-E-04
-- (Dependency-Track, OpenSSF Scorecard and OpenSourceMalware supply-chain
-- review) have live collectors, but their published cadences were
-- `event_driven` and `ad_hoc`.  The snapshot worker selects only
-- timer-compatible frequencies, so neither control ever received an
-- automatic snapshot and Test & Review kept showing
-- "첫 자동 수집 결과를 기다리고 있습니다".  Collect both daily, like SUP-C-05,
-- while supplier onboarding and change reviews stay separate evidence paths.
UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS control
WHERE instance_control.common_control_id = control.id
  AND control.control_key IN ('SUP-C-02', 'SUP-E-04')
  AND instance_control.frequency IS DISTINCT FROM 'daily';
