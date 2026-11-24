"""Entry point of the middleware.

Start a peer (it acts as client and server at the same time):

    python peer.py run                         # first peer: creates the project
    python peer.py invite                      # print an invitation to share
    python peer.py run --invite mwinv:...      # accept an invitation (join)
    python peer.py run --join 10.0.0.5:5050    # a member attaching to another member

Talk to a running peer (uses the same database, hence the same project key):

    python peer.py status  [--peer HOST:PORT]
    python peer.py submit monte_carlo_pi '{"samples": 2000000}' [--peer HOST:PORT]
    python peer.py leave SUPER_PEER_ID
    python peer.py tasks                       # list the available task types
"""
import argparse
import json
import sys
import time

import config


def _addr(text, default_port=None):
    host, _, port = text.rpartition(":")
    if not host:
        return text, default_port or config.PORT
    return host, int(port)


def cmd_run(args):
    import client_listen_thread
    import monitor
    import server_request_thread

    import register
    import security
    from monitor import Monitor

    monitor.start_routine()                        # Monitoring routine (3.6)
    server_request_thread.start_server(args.port)  # super-peer's socket
    if args.invite:
        print("joined super-peer", client_listen_thread.accept_invitation(args.invite))
    elif args.join:
        if security.project() is None:
            sys.exit("this peer is not in a project yet: use --invite with an invitation")
        host, port = _addr(args.join)
        print("joined super-peer", client_listen_thread.join(host, port))
    elif security.project() is None:
        security.create_project(Monitor.get_mac())
        print("created project", security.project()[0])
    if not register.super_peers():
        print("invitation for volunteers:\n ",
              security.make_invitation(Monitor.get_advertised_ip(), server_request_thread.port))
    client_listen_thread.start_heartbeat()         # sub-peer's socket
    print("peer running; Ctrl+C to stop")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        client_listen_thread.stop_heartbeat()
        server_request_thread.stop_server()


def cmd_invite(args):
    import security
    from monitor import Monitor
    print(security.make_invitation(args.host or Monitor.get_advertised_ip(), args.port))


def cmd_leave(args):
    import client_listen_thread
    client_listen_thread.leave(args.super_peer)
    print("left", args.super_peer)


def cmd_status(args):
    import protocol
    host, port = _addr(args.peer)
    print(json.dumps(protocol.request(host, port, {"type": "status"}), indent=2))


def cmd_submit(args):
    import protocol
    host, port = _addr(args.peer)
    params = json.loads(args.params) if args.params else {}
    reply = protocol.request(host, port, {"type": "submit", "task_type": args.task_type, "params": params},
                             timeout=config.TASK_TIMEOUT)
    print(json.dumps(reply, indent=2))
    return 0 if reply.get("ok") else 1


def cmd_tasks(args):
    import tasks
    for name, spec in tasks.TASK_TYPES.items():
        print("%-16s example params: %s" % (name, json.dumps(spec["example"])))


def main(argv=None):
    ap = argparse.ArgumentParser(description="P2P volunteer computing middleware")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="start this peer")
    r.add_argument("--port", type=int, default=config.PORT)
    r.add_argument("--invite", metavar="INVITATION", help="accept an invitation (mwinv:...)")
    r.add_argument("--join", metavar="HOST:PORT", help="attach to another member (needs a project already)")
    i = sub.add_parser("invite", help="print an invitation to this peer's project")
    i.add_argument("--host", help="address volunteers should connect to (default: this machine)")
    i.add_argument("--port", type=int, default=config.PORT)
    lv = sub.add_parser("leave", help="leave a super-peer")
    lv.add_argument("super_peer")
    s = sub.add_parser("status", help="show a peer's state")
    s.add_argument("--peer", default="127.0.0.1:%d" % config.PORT)
    j = sub.add_parser("submit", help="run a job on the network")
    j.add_argument("task_type")
    j.add_argument("params", nargs="?", help="JSON parameters")
    j.add_argument("--peer", default="127.0.0.1:%d" % config.PORT)
    sub.add_parser("tasks", help="list task types")
    args = ap.parse_args(argv)
    commands = {"run": cmd_run, "invite": cmd_invite, "leave": cmd_leave, "status": cmd_status,
                "submit": cmd_submit, "tasks": cmd_tasks}
    return commands[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
