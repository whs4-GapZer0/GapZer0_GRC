"""Business audit history; independent of HTTP operational logging.
Existing audit and assignment events remain the source of truth. No backfill.
"""
import base64
import binascii
import json
import re
from datetime import datetime

from flask import jsonify, request
from gapzero import db
from gapzero.auth import current_user
from gapzero.errors import ApiProblem

ACTIONS = {
    "assignment.changed": "담당자 변경",
    "evidence.uploaded": "증적 업로드",
    "evidence.version.created": "증적 새 버전 등록",
    "evidence_request.created": "증적 제출 요청",
    "evidence_request.submitted_existing": "기존 증적 제출",
    "evidence.reviewed": "증적 검토",
    "evidence.reviewer_changed": "증적 검토 담당자 변경",
}


def record_event(connection, instance_id, actor_id, event_type, subject_type, subject_id, after):
    """Called within the business transaction; never opens or commits a transaction.
    actor_id must come from the server's authenticated caller, not request JSON.
    Preserve the existing audit event format for existing consumers.
    """
    connection.execute("INSERT INTO audit.audit_streams(instance_id) VALUES (%s) ON CONFLICT(instance_id) DO NOTHING", (instance_id,))
    connection.execute("""INSERT INTO audit.audit_events(audit_stream_id,actor_id,event_type,subject_type,subject_id,after_state)
        SELECT id,%s,%s,%s,%s,%s FROM audit.audit_streams WHERE instance_id=%s""",
        (actor_id,event_type,subject_type,subject_id,json.dumps(after,ensure_ascii=False),instance_id))


EVENTS_SQL = """
WITH events AS (
 SELECT 'audit:' || e.id::text AS id,e.occurred_at,e.actor_id,e.event_type AS action,
        s.instance_id,e.subject_type,e.subject_id,e.after_state AS details,
        COALESCE(a.title,req.title,e.subject_id) AS subject_name
 FROM audit.audit_events e JOIN audit.audit_streams s ON s.id=e.audit_stream_id
 LEFT JOIN evidence.evidence_versions v ON e.subject_type='evidence_version' AND v.id=e.subject_id
 LEFT JOIN evidence.evidence_assets a ON a.id=v.evidence_asset_id
 LEFT JOIN evidence.evidence_requests req ON e.subject_type='evidence_request' AND req.id=e.subject_id
 WHERE e.event_type=ANY(%(actions)s)
 UNION ALL
 SELECT 'assignment:' || ev.id,ev.changed_at,ev.changed_by,'assignment.changed',
        COALESCE(i.id,ic.instance_id,issue_ic.instance_id,req_ic.instance_id),ev.resource_type,ev.resource_id,
        jsonb_build_object('previous_assignee_id',ev.previous_assignee_id,'assignee_id',ev.assignee_id),
        COALESCE(i.name,common.title,issue.title,req.title,ev.resource_id)
 FROM workflow.assignment_events ev
 LEFT JOIN grc.instances i ON ev.resource_type='instance' AND i.id=ev.resource_id
 LEFT JOIN grc.instance_controls ic ON ev.resource_type='control' AND ic.id=ev.resource_id
 LEFT JOIN catalog.common_controls common ON common.id=ic.common_control_id
 LEFT JOIN workflow.issues issue ON ev.resource_type='issue' AND issue.id=ev.resource_id
 LEFT JOIN grc.instance_controls issue_ic ON issue_ic.id=issue.instance_control_id
 LEFT JOIN evidence.evidence_requests req ON ev.resource_type='evidence_request' AND req.id=ev.resource_id
 LEFT JOIN grc.instance_controls req_ic ON req_ic.id=req.instance_control_id
)
SELECT e.*,actor.display_name AS actor_name,i.name AS instance_name,
       prev.display_name AS previous_assignee_name,following.display_name AS assignee_name
FROM events e LEFT JOIN iam.users actor ON actor.id=e.actor_id
 LEFT JOIN grc.instances i ON i.id=e.instance_id
 LEFT JOIN iam.users prev ON prev.id=COALESCE(e.details->>'previous_assignee_id',e.details->>'previous_reviewer_id')
 LEFT JOIN iam.users following ON following.id=COALESCE(e.details->>'assignee_id',e.details->>'reviewer_id')
WHERE (%(instance)s::text IS NULL OR e.instance_id=%(instance)s)
 AND (%(actor)s::text IS NULL OR e.actor_id=%(actor)s)
 AND (%(action)s::text IS NULL OR e.action=%(action)s)
 AND (%(at)s::timestamptz IS NULL OR (e.occurred_at,e.id)<(%(at)s::timestamptz,%(id)s::text))
ORDER BY e.occurred_at DESC,e.id DESC LIMIT %(limit)s
"""


def identifier(name):
    value=request.args.get(name)
    if value is not None and not re.fullmatch(r"[0-9]{12}",value):
        raise ApiProblem(400,"INVALID_AUDIT_FILTER",f"Invalid {name}")
    return value


def decode_cursor(value):
    if not value:
        return None,None
    try:
        if len(value)>512:
            raise ValueError()
        raw=json.loads(base64.b64decode(value,altchars=b"-_",validate=True))
        if not isinstance(raw,list) or len(raw)!=2 or not all(isinstance(item,str) for item in raw):
            raise ValueError()
        date=datetime.fromisoformat(raw[0])
        if date.tzinfo is None or not re.fullmatch(r"(?:audit:[0-9]{1,19}|assignment:[a-f0-9]{32})",raw[1]):
            raise ValueError()
        return date,raw[1]
    except (ValueError,TypeError,binascii.Error):
        raise ApiProblem(400,"INVALID_AUDIT_CURSOR","감사 기록 페이지 정보가 올바르지 않습니다.") from None


def list_business_audit():
    limit=request.args.get('limit','50')
    if not re.fullmatch(r'[0-9]{1,3}',limit) or not 1<=int(limit)<=100:
        raise ApiProblem(400,'INVALID_AUDIT_LIMIT','limit은 1~100이어야 합니다.')
    action=request.args.get('action')
    if action is not None and action not in ACTIONS:
        raise ApiProblem(400,'INVALID_AUDIT_ACTION','지원하지 않는 업무 종류입니다.')
    at,cursor_id=decode_cursor(request.args.get('cursor'))
    params={'actions':list(ACTIONS),'instance':identifier('instance_id'),'actor':identifier('actor_id'),
            'action':action,'at':at,'id':cursor_id,'limit':int(limit)+1}
    with db.transaction() as connection:
        # Single-company policy: authenticated members may read all business history.
        current_user(connection)
        rows=connection.execute(EVENTS_SQL,params).fetchall()
    more=len(rows)>int(limit)
    data=[]
    for row in rows[:int(limit)]:
        details=row['details'] or {}
        # Do not expose raw audit JSON: it may contain storage URLs or free-form comments.
        selected={key:details[key] for key in ('decision','previous_assignee_id','assignee_id','previous_reviewer_id','reviewer_id') if key in details}
        data.append({'id':row['id'],'occurred_at':row['occurred_at'].isoformat(),
            'actor':{'id':row['actor_id'],'display_name':row['actor_name']},
            'action':row['action'],'action_label':ACTIONS[row['action']],
            'instance':{'id':row['instance_id'],'name':row['instance_name']},
            'subject':{'type':row['subject_type'],'id':row['subject_id'],'name':row['subject_name']},
            'details':selected,'previous_assignee_name':row['previous_assignee_name'],'assignee_name':row['assignee_name']})
    cursor=base64.urlsafe_b64encode(json.dumps([data[-1]['occurred_at'],data[-1]['id']]).encode()).decode() if more else None
    response=jsonify(data=data,page={'limit':int(limit),'next_cursor':cursor})
    response.headers['Cache-Control']='private, no-store'
    return response


HANDLERS={'listBusinessAudit':list_business_audit}
