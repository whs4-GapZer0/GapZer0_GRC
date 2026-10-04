-- New events only: no backfill or deadline notifications. Atomic with business writes.
CREATE TABLE workflow.notifications (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 recipient_id text NOT NULL REFERENCES iam.users(id),
 kind text NOT NULL CHECK (kind IN ('verification_failed','evidence_requested','evidence_review_needed','evidence_changes_needed')),
 event_key text NOT NULL,
 title text NOT NULL,
 instance_name text NOT NULL DEFAULT '',
 control_name text NOT NULL DEFAULT '',
 href text NOT NULL CHECK (href LIKE '/%' AND href NOT LIKE '//%'),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 read_at timestamptz,
 CONSTRAINT notifications_event_unique UNIQUE(recipient_id, kind, event_key)
);
CREATE INDEX notifications_recipient_recent ON workflow.notifications(recipient_id, id DESC);
CREATE INDEX notifications_recipient_unread ON workflow.notifications(recipient_id, id DESC) WHERE read_at IS NULL;

CREATE FUNCTION workflow.capture_notification() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
 recipient text; kind text; event_key text; title text; target text;
 control_id text; v_instance_id text; request_id text; instance_name text := ''; control_name text := '';
 version_row evidence.evidence_versions%ROWTYPE;
 asset_row evidence.evidence_assets%ROWTYPE;
BEGIN
 IF TG_TABLE_NAME = 'test_runs' THEN
   IF NEW.status <> 'failed' OR NEW.completed_at IS NULL THEN RETURN NEW; END IF;
   IF TG_OP = 'UPDATE' THEN
     IF OLD.status = 'failed' AND OLD.completed_at IS NOT NULL THEN RETURN NEW; END IF;
   END IF;
   IF NOT EXISTS (SELECT 1 FROM testing.test_runs WHERE id=NEW.id AND status='failed' AND completed_at IS NOT NULL) THEN RETURN NEW; END IF;
   control_id := NEW.instance_control_id;
   kind := 'verification_failed'; event_key := NEW.id;
   title := '검증 실패가 발생했어요';
   target := '/control-items/' || control_id || '?tab=test';
 ELSIF TG_TABLE_NAME = 'evidence_requests' THEN
   IF NEW.state <> 'open' THEN RETURN NEW; END IF;
   IF TG_OP = 'UPDATE' THEN
     IF OLD.state <> 'draft' THEN RETURN NEW; END IF;
   END IF;
   IF EXISTS (SELECT 1 FROM evidence.evidence_requests WHERE id=NEW.id AND state='cancelled') THEN RETURN NEW; END IF;
   control_id := NEW.instance_control_id; recipient := NEW.assignee_id;
   IF recipient IS NULL THEN RETURN NEW; END IF;
   kind := 'evidence_requested'; event_key := NEW.id;
   title := '증적 제출 요청 · ' || NEW.title;
   target := '/control-items/' || control_id || '?tab=evidence&request=' || NEW.id;
 ELSE
   IF TG_TABLE_NAME = 'evidence_versions' THEN
     SELECT * INTO version_row FROM evidence.evidence_versions WHERE id=NEW.id;
     IF version_row.content_status <> 'available' THEN RETURN NEW; END IF;
     IF TG_OP = 'UPDATE' THEN
       IF OLD.content_status = 'available' THEN RETURN NEW; END IF;
     END IF;
     IF EXISTS (SELECT 1 FROM evidence.evidence_version_reviews WHERE evidence_version_id=NEW.id) THEN RETURN NEW; END IF;
     kind := 'evidence_review_needed'; event_key := NEW.id;
   ELSE
     IF NEW.decision NOT IN ('rejected','needs_information') THEN RETURN NEW; END IF;
     SELECT * INTO version_row FROM evidence.evidence_versions WHERE id=NEW.evidence_version_id;
     kind := 'evidence_changes_needed'; event_key := NEW.id::text;
   END IF;
   SELECT * INTO asset_row FROM evidence.evidence_assets WHERE id=version_row.evidence_asset_id;
   IF kind = 'evidence_review_needed' THEN
     -- System-collected snapshots are not manual review requests.
     IF asset_row.source_type = 'connector' AND NULLIF(version_row.metadata->>'reviewer_id','') IS NULL THEN RETURN NEW; END IF;
     recipient := COALESCE(NULLIF(version_row.metadata->>'reviewer_id',''),asset_row.owner_id);
     title := '증적 검토가 필요해요 · ' || asset_row.title;
   ELSE
     recipient := version_row.submitted_by;
     title := '증적 보완이 필요해요 · ' || asset_row.title;
   END IF;
   v_instance_id := asset_row.owner_instance_id;
   SELECT link.instance_control_id INTO control_id FROM evidence.control_evidence_links link
    JOIN grc.instance_controls ic ON ic.id=link.instance_control_id
    WHERE link.evidence_asset_id=asset_row.id AND link.unlinked_at IS NULL AND ic.instance_id=v_instance_id
    ORDER BY link.linked_at, link.id LIMIT 1;
   target := '/evidence?evidence=' || asset_row.id || '&version=' || version_row.id;
   IF kind='evidence_changes_needed' THEN
     SELECT req.id INTO request_id
      FROM evidence.evidence_request_submissions sub JOIN evidence.evidence_requests req ON req.id=sub.request_id
      WHERE sub.evidence_version_id=version_row.id ORDER BY sub.id LIMIT 1;
     IF request_id IS NOT NULL THEN
       SELECT instance_control_id INTO control_id FROM evidence.evidence_requests WHERE id=request_id;
       target := '/control-items/' || control_id || '?tab=evidence&request=' || request_id;
     END IF;
   END IF;
 END IF;
 IF control_id IS NOT NULL THEN
   SELECT i.id,i.name,c.control_key || ' · ' || c.title,
          CASE WHEN kind='verification_failed' THEN COALESCE(ic.owner_id,i.owner_id) ELSE recipient END
    INTO v_instance_id,instance_name,control_name,recipient
    FROM grc.instance_controls ic JOIN grc.instances i ON i.id=ic.instance_id
    JOIN catalog.common_controls c ON c.id=ic.common_control_id WHERE ic.id=control_id;
 ELSE
   SELECT name INTO instance_name FROM grc.instances WHERE id=v_instance_id;
 END IF;
 IF recipient IS NOT NULL THEN
   INSERT INTO workflow.notifications(recipient_id,kind,event_key,title,instance_name,control_name,href)
   VALUES(recipient,kind,event_key,title,COALESCE(instance_name,''),COALESCE(control_name,''),target)
   ON CONFLICT ON CONSTRAINT notifications_event_unique DO NOTHING;
 END IF;
 RETURN NEW;
END $$;
-- Deferred until commit: links and automatic review records created later in the
-- same transaction must be visible when deciding whether review is needed.
CREATE CONSTRAINT TRIGGER notifications_test_run AFTER INSERT OR UPDATE ON testing.test_runs
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION workflow.capture_notification();
CREATE CONSTRAINT TRIGGER notifications_request AFTER INSERT OR UPDATE ON evidence.evidence_requests
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION workflow.capture_notification();
CREATE CONSTRAINT TRIGGER notifications_version AFTER INSERT OR UPDATE ON evidence.evidence_versions
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION workflow.capture_notification();
CREATE CONSTRAINT TRIGGER notifications_review AFTER INSERT ON evidence.evidence_version_reviews
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION workflow.capture_notification();
