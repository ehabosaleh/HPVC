"""Command-line interface: ``middleware <command>`` (or ``python -m middleware``).

Start a peer (it acts as client and server at the same time):

    middleware run                          # first peer: creates the project
    middleware invite                       # print an invitation to share
    middleware run --invite mwinv:...       # accept an invitation (join)
    middleware run --join 10.0.0.5:5050     # a member attaching to another member
    middleware gui [--invite mwinv:...]     # the same, with the desktop interface

Talk to a running peer (uses the same database, hence the same project key):

    middleware status  [--peer HOST:PORT]
    middleware submit monte_carlo_pi '{"samples": 2000000}' [--peer HOST:PORT]
    middleware query                        # enquire sub-peers, print total FLOPS
    middleware leave SUPER_PEER_ID
    middleware tasks                        # list the available task types
"""
import argparse
import json
import sys
import time

from middleware import config
from middleware.compute import monitor, tasks
from middleware.compute.monitor import Monitor
from middleware.network import client, protocol, security, server
from middleware.storage import register


def _addr(text, default_port=None):
    host, _, port = text.rpartition(":")
    if not host:
        return text, default_port or config.PORT
    return host, int(port)


def start_peer(port=None, invite=None, join=None):
    """Start the monitoring routine, both sockets and the heartbeat."""
    monitor.start_routine()                        # monitoring routine (3.6)
    server.start_server(port)                      # super-peer's socket
    if invite:
        print("joined super-peer", client.accept_invitation(invite))
    elif join:
        if security.project() is None:
            sys.exit("this peer is not in a project yet: use --invite with an invitation")
        host, join_port = _addr(join)
        print("joined super-peer", client.join(host, join_port))
    elif security.project() is None:
        security.create_project(Monitor.get_mac())
        print("created project", security.project()[0])
    if not register.super_peers():
        print("invitation for volunteers:\n ",
              security.make_invitation(Monitor.get_advertised_ip(), server.port))
    client.start_heartbeat()                       # sub-peer's socket
    sys.stdout.flush()


def cmd_run(args):
    start_peer(args.port, args.invite, args.join)
    print("peer running; Ctrl+C to stop", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        client.stop_heartbeat()
        server.stop_server()


def cmd_gui(args):
    from middleware import gui  # imported here: tkinter is not always installed
    gui.run(args.port, args.invite, args.join)


def cmd_invite(args):
    print(security.make_invitation(args.host or Monitor.get_advertised_ip(), args.port))


def cmd_leave(args):
    client.leave(args.super_peer)
    print("left", args.super_peer)


def cmd_query(args):
    from middleware import query
    query.main()


def cmd_status(args):
    host, port = _addr(args.peer)
    print(json.dumps(protocol.request(host, port, {"type": "status"}), indent=2))


def cmd_submit(args):
    host, port = _addr(args.peer)
    params = json.loads(args.params) if args.params else {}
    reply = protocol.request(host, port, {"type": "submit", "task_type": args.task_type, "params": params},
                             timeout=config.TASK_TIMEOUT)
    print(json.dumps(reply, indent=2))
    return 0 if reply.get("ok") else 1


def cmd_tasks(args):
    for name, spec in tasks.TASK_TYPES.items():
        print("%-16s example params: %s" % (name, json.dumps(spec["example"])))


def build_parser():
    ap = argparse.ArgumentParser(prog="middleware", description="P2P volunteer computing middleware")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, helptext in (("run", "start this peer"), ("gui", "start this peer with the desktop interface")):
        r = sub.add_parser(name, help=helptext)
        r.add_argument("--port", type=int, default=config.PORT)
        r.add_argument("--invite", metavar="INVITATION", help="accept an invitation (mwinv:...)")
        r.add_argument("--join", metavar="HOST:PORT", help="attach to another member (needs a project already)")
    i = sub.add_parser("invite", help="print an invitation to this peer's project")
    i.add_argument("--host", help="address volunteers should connect to (default: this machine)")
    i.add_argument("--port", type=int, default=config.PORT)
    lv = sub.add_parser("leave", help="leave a super-peer")
    lv.add_argument("super_peer")
    sub.add_parser("query", help="enquire every sub-peer and print the total computing power")
    s = sub.add_parser("status", help="show a peer's state")
    s.add_argument("--peer", default="127.0.0.1:%d" % config.PORT)
    j = sub.add_parser("submit", help="run a job on the network")
    j.add_argument("task_type")
    j.add_argument("params", nargs="?", help="JSON parameters")
    j.add_argument("--peer", default="127.0.0.1:%d" % config.PORT)
    sub.add_parser("tasks", help="list task types")
    return ap


COMMANDS = {"run": cmd_run, "gui": cmd_gui, "invite": cmd_invite, "leave": cmd_leave, "query": cmd_query,
            "status": cmd_status, "submit": cmd_submit, "tasks": cmd_tasks}


def main(argv=None):
    args = build_parser().parse_args(argv)
    return COMMANDS[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
