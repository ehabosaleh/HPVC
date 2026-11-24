"""Project membership: invitations and message authentication.

The paper's model is that a user creates a computing environment and
grows it by sharing a project invitation; whoever accepts it joins and
contributes resources. Here an invitation carries the address of the
inviting peer and the project's secret key. Every message between peers is
signed with that key (HMAC-SHA256), so only project members can join,
submit work, enquire or hand out tasks; a message from outside the project,
or one modified on the way, is rejected.

The key lives in the local database (table `project`), so a peer keeps its
membership across restarts.
"""
import base64
import hashlib
import hmac
import json
import secrets
import time

from middleware.storage import db


MAX_CLOCK_SKEW = 300  # seconds a signed message stays valid (limits replay)
INVITE_PREFIX = "mwinv:"

_cached = None


class AuthError(Exception):
    pass


# --- project key -------------------------------------------------------------

def project():
    """(project_id, key) of the project this peer belongs to, or None."""
    global _cached
    if _cached is None:
        row = db.execute("select project_id, project_key from project", fetch="one")
        if row:
            _cached = (row[0], row[1])
    return _cached


def create_project(owner_mac):
    """Start a new project with this peer as its owner (the root of the tree)."""
    global _cached
    project_id = secrets.token_hex(6)
    key = secrets.token_urlsafe(32)
    db.execute("delete from project")
    db.execute("insert into project(project_id, project_key, owner_mac, created_at) values(%s,%s,%s,%s)",
               (project_id, key, owner_mac, db.now()))
    _cached = (project_id, key)
    return _cached


def set_project(project_id, key, owner_mac=""):
    global _cached
    db.execute("delete from project")
    db.execute("insert into project(project_id, project_key, owner_mac, created_at) values(%s,%s,%s,%s)",
               (project_id, key, owner_mac, db.now()))
    _cached = (project_id, key)


def ensure_project(owner_mac):
    return project() or create_project(owner_mac)


# --- invitations ---------------------------------------------------------------

def make_invitation(host, port):
    proj = project()
    if proj is None:
        raise AuthError("this peer is not part of a project yet")
    body = json.dumps({"host": host, "port": int(port), "project": proj[0], "key": proj[1]})
    return INVITE_PREFIX + base64.urlsafe_b64encode(body.encode()).decode()


def parse_invitation(text):
    text = text.strip()
    if not text.startswith(INVITE_PREFIX):
        raise AuthError("not an invitation (expected it to start with %r)" % INVITE_PREFIX)
    try:
        data = json.loads(base64.urlsafe_b64decode(text[len(INVITE_PREFIX):].encode()))
        return data["host"], int(data["port"]), data["project"], data["key"]
    except Exception as e:
        raise AuthError("malformed invitation: %s" % e)


# --- signing -------------------------------------------------------------------

def _digest(key, msg):
    body = json.dumps({k: v for k, v in msg.items() if k != "auth"}, sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()


def sign(msg, key=None):
    proj = project()
    key = key or (proj[1] if proj else None)
    if key is None:
        return msg
    msg = dict(msg, ts=int(time.time()), project=proj[0] if proj else None)
    msg["auth"] = _digest(key, msg)
    return msg


def verify(msg, key=None):
    """Raise AuthError unless `msg` was signed with this project's key."""
    proj = project()
    key = key or (proj[1] if proj else None)
    if key is None:
        raise AuthError("this peer has no project key; start it with an invitation")
    if "auth" not in msg:
        raise AuthError("unsigned message")
    if not hmac.compare_digest(str(msg["auth"]), _digest(key, msg)):
        raise AuthError("bad signature (not a member of this project?)")
    if abs(time.time() - float(msg.get("ts", 0))) > MAX_CLOCK_SKEW:
        raise AuthError("message expired (clocks out of sync?)")
    return msg


def reset_cache():
    global _cached
    _cached = None
