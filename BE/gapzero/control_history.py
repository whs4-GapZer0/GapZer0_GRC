"""Read-only control history composed from existing workflow and business events."""
import base64
import json
import re
from datetime import datetime
from gapzero.business_audit import ACTIONS, EVENTS_SQL

# Reuse the business event projection; add control scope before pagination.
SQL = EVENTS_SQL.split("SELECT e.*,actor.display_name", 1)[0] + """
, scoped AS (
 SELECT e.id,e.occurred_at,e.actor_id,e.action AS type,e.subject_type,e.subject_id,
        e.subject_name,e.details,NULL::text AS summary,'business'::text AS source
 FROM events e
 WHERE (
   (e.subject_type='control' AND e.subject_id=%(control)s)
   OR (e.subject_type='issue' AND EXISTS (
       SELECT 1 FROM workflow.issues i WHERE i.id=e.subject_id AND i.instance_control_id=%(control)s))
   OR (e.subject_type='evidence_request' AND EXISTS (
       SELECT 1 FROM evidence.evidence_requests r WHERE r.id=e.subject_id AND r.instance_control_id=%(control)s))
   OR (e.subject_type='evidence_version' AND (
       e.details->'instance_control_ids' ? %(control)s
       OR (NOT (e.details ? 'instance_control_ids') AND EXISTS (
           SELECT 1 FROM evidence.evidence_versions v
           JOIN evidence.control_evidence_links l ON l.evidence_asset_id=v.evidence_asset_id
           WHERE v.id=e.subject_id AND l.instance_control_id=%(control)s
             AND l.linked_at<=e.occurred_at AND (l.unlinked_at IS NULL OR l.unlinked_at>e.occurred_at)
             AND (l.link_mode='rolling' OR l.snapshot_version_id=v.id)
       ))
   ))
 )
 UNION ALL
 SELECT 'workflow:' || e.id,e.occurred_at,e.actor_id,e.type,e.subject_type,e.subject_id,
        NULL::text,'{}'::jsonb,e.summary,'workflow'
 FROM workflow.control_events e WHERE e.instance_control_id=%(control)s
)
SELECT e.*,u.display_name AS actor_name,
       prev.display_name AS previous_name,nxt.display_name AS next_name,v.evidence_asset_id
FROM scoped e LEFT JOIN iam.users u ON u.id=e.actor_id
LEFT JOIN evidence.evidence_versions v ON e.subject_type='evidence_version' AND v.id=e.subject_id
LEFT JOIN iam.users prev ON prev.id=COALESCE(e.details->>'previous_assignee_id',e.details->>'previous_reviewer_id')
LEFT JOIN iam.users nxt ON nxt.id=COALESCE(e.details->>'assignee_id',e.details->>'reviewer_id')
WHERE (%(at)s::timestamptz IS NULL OR (e.occurred_at,e.id)<(%(at)s::timestamptz,%(id)s::text))
ORDER BY e.occurred_at DESC,e.id DESC LIMIT %(limit)s
"""


def list_history(connection, control_id, args):
    from domain_service import DomainError
    try:
        limit=int(args.get('limit',50))
        if not 1<=limit<=100: raise ValueError()
        at=last=None
        if args.get('cursor'):
            cursor=args['cursor']
            if len(cursor)>1024: raise ValueError()
            scope,at,last=json.loads(base64.b64decode(cursor,altchars=b'-_',validate=True))
            if scope!=control_id or not isinstance(last,str) or not re.fullmatch(r'(audit|assignment|workflow):[a-zA-Z0-9-]+',last): raise ValueError()
            at=datetime.fromisoformat(at)
            if at.tzinfo is None: raise ValueError()
    except (ValueError,TypeError,UnicodeError):
        raise DomainError(422,'Invalid timeline limit or cursor') from None
    rows=connection.execute(SQL,dict(control=control_id,actions=list(ACTIONS),at=at,id=last,limit=limit+1)).fetchall()
    data=[]
    decisions={'accepted':'증적 승인','rejected':'증적 반려','needs_information':'증적 보완 요청'}
    for row in rows[:limit]:
        details=row['details'] or {}
        summary=row['summary'] or decisions.get(details.get('decision'),ACTIONS.get(row['type'],'업무 변경'))
        transition=None
        if row['type'] in ('assignment.changed','evidence.reviewer_changed'):
            transition={'from':row['previous_name'] or '미지정','to':row['next_name'] or '미지정'}
        # Only internal destinations; never emit storage URLs or raw audit metadata.
        href=None
        if row['subject_type']=='evidence_version': href='/evidence?evidence='+row['evidence_asset_id']+'&version='+row['subject_id'] if row['evidence_asset_id'] else None
        if row['subject_type']=='evidence_request': href='/control-items/'+control_id+'?tab=evidence&request='+row['subject_id']
        if row['subject_type']=='issue': href='/improvements?control='+control_id
        data.append(dict(id=row['id'],type=row['type'],source=row['source'],subject_type=row['subject_type'],
            subject_id=row['subject_id'],subject_name=row['subject_name'],occurred_at=row['occurred_at'].isoformat(),
            summary=summary,actor={'id':row['actor_id'],'display_name':row['actor_name']} if row['actor_id'] else None,
            transition=transition,href=href))
    cursor=None
    if len(rows)>limit:
        cursor=base64.urlsafe_b64encode(json.dumps([control_id,data[-1]['occurred_at'],data[-1]['id']]).encode()).decode()
    return {'data':data,'page':{'limit':limit,'next_cursor':cursor}}
