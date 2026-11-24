"""Client side of a peer: talks to the super-peer(s) this machine has joined.

Joining a super-peer is how a volunteer accepts a project invitation: it
sends its resources, the super-peer records it as a sub-peer, and both sides
store the link in network_tree / computing_tree. Afterwards the sub-peer
re-reports its resources every HEARTBEAT_INTERVAL seconds so the super-peer
knows it is still alive and how much it can give.

Fault tolerance (no single point of failure): every acknowledgement carries
the super-peer's own chain of super-peers and its other sub-peers. If the
super-peer stays unreachable for FAILOVER_AFTER seconds, the sub-peer
rejoins the next peer up the chain, so its whole subtree stays connected.
If the failed peer was the root, its sub-peers reorganise among themselves:
each joins the live sibling with the smallest identifier, and that sibling
becomes the new root.

Work itself arrives through the server side (server), since
the super-peer connects to the sub-peer's port to hand out jobs.
"""
import datetime
import threading

from middleware import config
from middleware.compute.monitor import Monitor
from middleware.network import protocol
from middleware.network import security
from middleware.network import server
from middleware.storage import db
from middleware.storage import register


_stop = threading.Event()
_siblings = {}  # super-peer mac -> [{mac, ip, port}] of its other sub-peers


def _hello(msg_type):
    return dict({"type": msg_type}, **server.my_identity(),
                **server.resource_report())


def _accept(reply, super_ip, super_port, primary=False):
    """Store what a super-peer's acknowledgement tells us about the tree.

    The chain of ancestors follows our primary super-peer: the first one we
    joined, or the one we moved to in a failover (primary=True).
    """
    super_mac = str(reply["mac"])
    _siblings[super_mac] = reply.get("siblings", [])
    chain = register.ancestors()
    if primary or not chain or chain[0]["mac"] == super_mac:
        register.set_ancestors([{"mac": super_mac, "ip": super_ip, "port": int(super_port)}]
                               + reply.get("ancestors", []))
    return super_mac


def join(super_ip, super_port=config.PORT, key=None, primary=False):
    """Become a sub-peer of the peer at super_ip:super_port.

    `key` is the project key from an invitation; once the join succeeds it
    is stored, making this machine a member of the project.
    """
    reply = protocol.request(super_ip, super_port, _hello("join"), key=key)
    if reply.get("type") != "ack" or not reply.get("ok"):
        raise RuntimeError("join refused: %s" % reply.get("error", reply))
    if key is not None:
        security.set_project(reply.get("project"), key, owner_mac="")
    super_mac = str(reply["mac"])
    report = server.resource_report()
    register.add_record(super_mac, super_ip, "network_tree", port=int(super_port),
                        sub_port=server.port)
    register.add_record(super_mac, super_ip, "computing_tree", report["ram"], report["flops"])
    _accept(reply, super_ip, super_port, primary=primary)
    return super_mac


def accept_invitation(invitation):
    """Join the project and the peer named in an invitation (see `middleware invite`)."""
    host, port, project_id, key = security.parse_invitation(invitation)
    current = security.project()
    connected = register.super_peers() or register.sub_peers(only_alive=False)
    if current and current[0] != project_id and connected:
        # A peer that is still alone in its own project may switch; one with
        # links would strand its sub-peers in the old project.
        raise RuntimeError("this peer already belongs to project %s; use a separate database "
                           "(MW_DB_NAME / MW_SQLITE_PATH) for another project" % current[0])
    return join(host, port, key=key, primary=not register.super_peers())


def leave(super_mac):
    """Leave a super-peer on purpose (it forgets us right away)."""
    for mac, ip, port in register.super_peers():
        if mac == super_mac:
            try:
                protocol.request(ip, port, {"type": "leave", "mac": Monitor.get_mac()})
            except (OSError, security.AuthError):
                pass
    register.drop_super_peer(super_mac)
    chain = register.ancestors()
    if chain and chain[0]["mac"] == super_mac:
        register.set_ancestors([])


def _unreachable_too_long(super_mac):
    last = register.super_peer_last_seen(super_mac)
    if last is None:
        return True
    cutoff = db.now() - datetime.timedelta(seconds=config.FAILOVER_AFTER)
    return last < str(cutoff)


def failover(dead_mac):
    """Our super-peer `dead_mac` is gone: reconnect ourselves (and our subtree)."""
    me = Monitor.get_mac()
    chain = register.ancestors()
    above = []
    if chain and chain[0]["mac"] == dead_mac:
        above = chain[1:]
    # Root failed (nothing above): the sibling with the smallest id becomes root.
    siblings = sorted((s for s in _siblings.get(dead_mac, []) if str(s["mac"]) < me), key=lambda s: str(s["mac"]))
    for cand in above + siblings:
        try:
            new_super = join(cand["ip"], cand["port"], primary=True)
        except Exception:
            continue
        register.drop_super_peer(dead_mac)
        print("super-peer %s lost; rejoined under %s" % (dead_mac, new_super))
        return new_super
    if not above:
        # No live peer above us or smaller than us: we are the new root.
        register.drop_super_peer(dead_mac)
        register.set_ancestors([])
        print("super-peer %s lost; this peer is now a root" % dead_mac)
    return None


def respond_to_request():
    """Report our resources to every super-peer we have joined (one heartbeat)."""
    register.update_ip()
    reached = []
    for super_mac, super_ip, super_port in register.super_peers():
        try:
            reply = protocol.request(super_ip, super_port, _hello("register"))
        except (OSError, security.AuthError):
            if _unreachable_too_long(super_mac):
                failover(super_mac)
            continue
        if not reply.get("ok"):
            continue
        register.touch_super_peer(super_mac)
        report = server.resource_report()
        register.add_record(super_mac, super_ip, "computing_tree", report["ram"], report["flops"])
        _accept(reply, super_ip, super_port)
        reached.append(super_mac)
    return reached


def heartbeat_loop():
    """Runs in the background: heartbeat upwards, forget long-silent sub-peers."""
    while not _stop.is_set():
        try:
            respond_to_request()
            register.prune_stale()
        except Exception as e:
            print("heartbeat error:", e)
        _stop.wait(config.HEARTBEAT_INTERVAL)


def start_heartbeat():
    t = threading.Thread(target=heartbeat_loop, name="mw-heartbeat", daemon=True)
    t.start()
    return t


def stop_heartbeat():
    _stop.set()
