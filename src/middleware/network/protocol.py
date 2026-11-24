"""Wire protocol between peers.

Messages are JSON objects framed with a 4-byte big-endian length prefix.

The original code used pickle, which lets any peer run arbitrary code on
the receiver (unpickling is code execution). That is unacceptable when
strangers' machines talk to each other, so JSON is used instead.
Every message is also signed with the project key (see middleware.network.security); the
receiver rejects messages from outside the project.

Message types (field "type"):
  enquire   super -> sub   {"mac", "ip", "port"}         ask a sub-peer to report
  register  sub -> super   {"mac", "ip", "port", "flops", "ram", "cores"}
  ack       any            {"ok": true}
  join      sub -> super   same as register; opens a new link
  leave     sub -> super   {"mac"}                        remove the link
  task      super -> sub   {"task_id", "task_type", "super_peer", "params" | "chunks"}
                           ("chunks" = leftover work migrated from another peer)
  result    sub -> super   {"packet": result packet, see work_engine.result_packet}
  status    client -> any  {}                             ask for a summary
  submit    client -> any  {"task_type", "params"}        run a job on the tree
  error     any            {"error"}

Signed messages additionally carry "ts", "project" and "auth".
"""
import json
import socket
import struct

from middleware import config
from middleware.network import security


MAX_MESSAGE = 64 * 1024 * 1024


def send_msg(sock, msg):
    data = json.dumps(msg).encode("utf-8")
    sock.sendall(struct.pack(">I", len(data)) + data)


def _recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed by peer")
        buf.extend(chunk)
    return bytes(buf)


def recv_msg(sock):
    (length,) = struct.unpack(">I", _recv_exact(sock, 4))
    if length > MAX_MESSAGE:
        raise ValueError("message too large: %d bytes" % length)
    msg = json.loads(_recv_exact(sock, length).decode("utf-8"))
    if not isinstance(msg, dict) or "type" not in msg:
        raise ValueError("malformed message")
    return msg


def request(ip, port, msg, timeout=None, key=None):
    """Open a connection, send one signed message and return the verified reply.

    `key` overrides the stored project key (used while accepting an invitation).
    """
    with socket.create_connection((ip, int(port)), timeout=timeout or config.SOCKET_TIMEOUT) as s:
        send_msg(s, security.sign(msg, key))
        reply = recv_msg(s)
    if reply.get("type") == "error" and "auth" not in reply:
        # Unsigned errors come from peers that rejected our signature.
        raise security.AuthError(reply.get("error", "rejected"))
    return security.verify(reply, key)
