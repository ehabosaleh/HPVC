"""Server side of a peer: listens on the middleware port and answers other peers.

Every peer runs this server. As a super-peer it accepts joins and resource
reports from its sub-peers and asks them for updates ("enquire"); as a
sub-peer it answers enquiries and executes work units sent from above.
"""
import socketserver
import threading
import traceback

from middleware import config
from middleware.compute import scheduler
from middleware.compute import work_engine
from middleware.compute.monitor import Monitor
from middleware.network import protocol
from middleware.network import security
from middleware.storage import register


port = config.PORT
_server = None


def my_identity():
    return {"mac": Monitor.get_mac(), "ip": Monitor.get_advertised_ip(), "port": port}


def resource_report():
    """Resources advertised upwards: own RAM, FLOPS of the whole subtree."""
    snap = Monitor.snapshot()
    snap["flops"] = round(register.total_computing_power(), 3)
    snap["sub_peers"] = len(register.sub_peers())
    return snap


# --- message handlers -----------------------------------------------------

def _handle_register(msg, addr):
    """A sub-peer joins or reports its resources (join / register).

    The reply carries our chain of super-peers (so the sub-peer can rejoin
    higher up if we fail) and our other live sub-peers, its siblings (so the
    subtree can reorganise itself if we are the root and fail).
    """
    me = Monitor.get_mac()
    sub_mac = str(msg["mac"])
    chain = register.ancestors()
    if sub_mac == me or sub_mac in [a["mac"] for a in chain]:
        # Accepting would make a loop: tasks and FLOPS would circulate forever.
        return {"type": "ack", "ok": False, "error": "%s is above %s in the tree; joining would create a loop"
                                                     % (sub_mac, me)}
    sub_ip = msg.get("ip") or addr[0]
    sub_port = int(msg.get("port", config.PORT))
    my_ip = Monitor.get_advertised_ip()
    register.add_record(me, my_ip, "network_tree", sub_mac=sub_mac, sub_ip=sub_ip, port=port, sub_port=sub_port)
    register.add_record(me, my_ip, "computing_tree", ram=msg.get("ram", 0), flops=msg.get("flops", 0),
                        sub_mac=sub_mac, sub_ip=sub_ip)
    siblings = [{"mac": p["mac"], "ip": p["ip"], "port": p["port"]}
                for p in register.sub_peers() if p["mac"] != sub_mac]
    return dict({"type": "ack", "ok": True, "ancestors": chain, "siblings": siblings}, **my_identity())


def _handle_leave(msg, addr):
    me = Monitor.get_mac()
    register.delete_record(me, "network_tree", str(msg["mac"]))
    register.delete_record(me, "computing_tree", str(msg["mac"]))
    return {"type": "ack", "ok": True}


def _handle_enquire(msg, addr):
    """Our super-peer asks for our resources; remember it and report."""
    super_mac = str(msg["mac"])
    if super_mac in [p["mac"] for p in register.sub_peers(only_alive=False)]:
        return {"type": "error", "error": "%s is our sub-peer, it cannot be our super-peer" % super_mac}
    super_ip = msg.get("ip") or addr[0]
    super_port = int(msg.get("port", config.PORT))
    report = resource_report()
    register.add_record(super_mac, super_ip, "network_tree", port=super_port, sub_port=port)
    register.add_record(super_mac, super_ip, "computing_tree", report["ram"], report["flops"])
    return dict({"type": "register"}, **my_identity(), **report)


def _handle_task(msg, addr):
    """Work from our super-peer: run it (client version) or schedule it on our
    own sub-peers too (server version) and answer with a result packet."""
    task_id = msg.get("task_id")
    path = [str(m) for m in msg.get("path", [])]
    try:
        if Monitor.get_mac() in path:
            raise RuntimeError("task came back to %s: loop in the tree" % Monitor.get_mac())
        packet = scheduler.run_units(msg["task_type"], task_id, super_peer=msg.get("super_peer"),
                                     params=msg.get("params"), chunks=msg.get("chunks"), path=path)
    except Exception as e:
        packet = work_engine.result_packet(task_id, msg.get("super_peer"), status=work_engine.FAILED,
                                           leftover=msg.get("chunks") or [msg.get("params")], error=str(e))
    return {"type": "result", "packet": packet}


def _handle_status(msg, addr):
    return dict({"type": "status",
                 "super_peers": [list(r) for r in register.super_peers()],
                 "ancestors": register.ancestors(),
                 "sub_peers": register.sub_peers(only_alive=False),
                 "total_flops": register.total_computing_power(),
                 "engine_state": work_engine.ENGINE.state,
                 "jobs": scheduler.WORK_POOL.jobs()},
                **my_identity(), **Monitor.snapshot())


def _handle_submit(msg, addr):
    try:
        return dict({"type": "job", "ok": True}, **scheduler.run_job(msg["task_type"], msg.get("params", {})))
    except Exception as e:
        return {"type": "job", "ok": False, "error": str(e)}


HANDLERS = {
    "join": _handle_register,
    "register": _handle_register,
    "leave": _handle_leave,
    "enquire": _handle_enquire,
    "task": _handle_task,
    "status": _handle_status,
    "submit": _handle_submit,
}


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(config.TASK_TIMEOUT)
        try:
            msg = protocol.recv_msg(self.request)
            security.verify(msg)
        except security.AuthError as e:
            # Not a project member: answer unsigned and do nothing else.
            self._send({"type": "error", "error": "unauthorized: %s" % e})
            return
        except Exception as e:
            self._send({"type": "error", "error": "bad request: %s" % e})
            return
        try:
            handler = HANDLERS.get(msg["type"])
            if handler is None:
                reply = {"type": "error", "error": "unknown message type %r" % msg["type"]}
            else:
                reply = handler(msg, self.client_address)
        except Exception as e:
            traceback.print_exc()
            reply = {"type": "error", "error": str(e)}
        self._send(security.sign(reply))

    def _send(self, reply):
        try:
            protocol.send_msg(self.request, reply)
        except OSError:
            pass


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_server(listen_port=None):
    """Start listening in a background thread and return the server."""
    global port, _server
    port = listen_port or config.PORT
    _server = _Server(("", port), _Handler)  # bind to every address the machine has
    threading.Thread(target=_server.serve_forever, name="mw-server", daemon=True).start()
    print("listening on port", port, "as", Monitor.get_mac())
    return _server


def stop_server():
    if _server is not None:
        _server.shutdown()
        _server.server_close()


# --- super-peer side of "enquire" ------------------------------------------

def get_respondents():
    """Ask every known sub-peer for fresh resources; return those that answered."""
    me = Monitor.get_mac()
    my_ip = Monitor.get_advertised_ip()
    answered = []
    for peer in register.sub_peers(only_alive=False):
        try:
            reply = protocol.request(peer["ip"], peer["port"], dict({"type": "enquire"}, **my_identity()))
        except OSError:
            continue
        if reply.get("type") != "register":
            continue
        register.add_record(me, my_ip, "computing_tree", ram=reply.get("ram", 0), flops=reply.get("flops", 0),
                            sub_mac=peer["mac"], sub_ip=peer["ip"])
        answered.append(peer["mac"])
    return answered
