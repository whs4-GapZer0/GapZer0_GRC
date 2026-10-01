-- The catalog control ID sequence is the published Framework v0.1 row order.
-- Expose it through the workflow compatibility view so operational registers
-- retain the same GOV-first order as the source control catalog.
CREATE OR REPLACE VIEW workflow_api.grc_common_controls AS
 SELECT c.id,c.control_key,c.title,r.domain,
 row_number() OVER (PARTITION BY c.framework_release_id ORDER BY c.id)::integer AS display_order,
 CASE WHEN f.status='published' THEN c.status ELSE 'retired' END AS status
 FROM catalog.common_controls c JOIN catalog.framework_releases f ON f.id=c.framework_release_id
 JOIN LATERAL (SELECT domain FROM catalog.common_control_revisions WHERE common_control_id=c.id ORDER BY id DESC LIMIT 1) r ON true;
