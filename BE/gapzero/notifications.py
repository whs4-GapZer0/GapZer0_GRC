"""Recipient-scoped inbox. Reading notifications never changes business records."""
from flask import jsonify, request
from gapzero import db
from gapzero.auth import current_user
from gapzero.errors import ApiProblem


def number(value, name):
    if not isinstance(value, str) or len(value) > 19 or not value.isascii() or not value.isdigit() or not 0 < int(value) <= 9223372036854775807:
        raise ApiProblem(400, "INVALID_NOTIFICATION_PARAMETER", f"Invalid {name}")
    return int(value)


def list_notifications():
    unread = request.args.get("filter", "all")
    if unread not in {"all", "unread"}:
        raise ApiProblem(400, "INVALID_FILTER", "filter must be all or unread")
    limit = number(request.args.get("limit", "20"), "limit")
    if limit > 100:
        raise ApiProblem(400, "INVALID_LIMIT", "limit must be at most 100")
    before = number(request.args["before"], "before") if "before" in request.args else None
    with db.transaction() as connection:
        # The page, unread count and read-all boundary share one snapshot.
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        actor = current_user(connection)
        stats = connection.execute("SELECT count(*) FILTER (WHERE read_at IS NULL) AS unread_count, COALESCE(max(id),0) AS through_id FROM workflow.notifications WHERE recipient_id=%s", (actor.id,)).fetchone()
        rows = connection.execute("""SELECT id,kind,title,instance_name,control_name,href,created_at,read_at
            FROM workflow.notifications WHERE recipient_id=%s
            AND (%s=false OR read_at IS NULL) AND (%s::bigint IS NULL OR id<%s)
            ORDER BY id DESC LIMIT %s""", (actor.id, unread == "unread", before, before, limit+1)).fetchall()
        more = len(rows) > limit
        data = [{**row, "id": str(row["id"]), "created_at": row["created_at"].isoformat(),
                 "read_at": row["read_at"].isoformat() if row["read_at"] else None} for row in rows[:limit]]
    return jsonify(data=data, unread_count=stats["unread_count"], through_id=str(stats["through_id"]),
                   next_cursor=data[-1]["id"] if more else None)


def read_notification(notificationId):
    identifier = number(notificationId, "id")
    with db.transaction() as connection:
        actor = current_user(connection)
        row = connection.execute("UPDATE workflow.notifications SET read_at=COALESCE(read_at,clock_timestamp()) WHERE id=%s AND recipient_id=%s RETURNING id", (identifier, actor.id)).fetchone()
        if row is None:
            raise ApiProblem(404, "NOTIFICATION_NOT_FOUND", "알림을 찾을 수 없습니다.")
    return jsonify(id=str(identifier), read=True)


def read_all_notifications():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"through_id"}:
        raise ApiProblem(400, "INVALID_BODY", "through_id is required")
    boundary = number(body["through_id"], "through_id")
    with db.transaction() as connection:
        actor = current_user(connection)
        connection.execute("UPDATE workflow.notifications SET read_at=clock_timestamp() WHERE recipient_id=%s AND id<=%s AND read_at IS NULL", (actor.id, boundary))
    return jsonify(read=True)


HANDLERS = {"listNotifications": list_notifications, "readNotification": read_notification, "readAllNotifications": read_all_notifications}
