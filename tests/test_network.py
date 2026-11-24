"""End-to-end test: real peer processes on this machine (SQLite backend).

Tree built by invitations:      A
                              /   \\
                             B     C
                             |     |
                             D     E (busy volunteer)

Then: jobs, outsiders, loop prevention, a busy volunteer, and failover when
a super-peer and then the root disappear.

    python -m unittest tests.test_network      (about 15 seconds)
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_tmp = tempfile.mkdtemp()
os.environ.update(MW_DB_BACKEND="sqlite", MW_SQLITE_PATH=os.path.join(_tmp, "client.db"), MW_NODE_ID="tester")
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

from middleware.network import protocol, security  # noqa: E402

COMMON = dict(MW_DB_BACKEND="sqlite", MW_ADVERTISE_IP="127.0.0.1", MW_HEARTBEAT_INTERVAL="1",
              MW_STALE_AFTER="4", MW_FAILOVER_AFTER="3", MW_PRUNE_AFTER="60", MW_MONITOR_INTERVAL="1",
              MW_PAUSE_POLL="0.2", PYTHONUNBUFFERED="1", PYTHONPATH=SRC)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(predicate, timeout=30, what="condition"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if predicate():
                return
        except Exception:
            pass
        time.sleep(0.3)
    raise AssertionError("timed out waiting for " + what)


class Peer:
    def __init__(self, name, **extra_env):
        self.name, self.port = name, free_port()
        self.env = dict(os.environ, **COMMON, MW_NODE_ID=name,
                        MW_SQLITE_PATH=os.path.join(_tmp, name + ".db"), **extra_env)
        self.proc = None

    def start(self, invitation=None):
        cmd = [sys.executable, "-m", "middleware", "run", "--port", str(self.port)]
        if invitation:
            cmd += ["--invite", invitation]
        self.log = open(os.path.join(_tmp, self.name + ".log"), "w")
        self.proc = subprocess.Popen(cmd, cwd=ROOT, env=self.env, stdout=self.log, stderr=subprocess.STDOUT)
        wait_for(self._listening, 15, "%s to listen" % self.name)
        return self

    def _listening(self):
        with socket.create_connection(("127.0.0.1", self.port), timeout=0.5):
            return True

    def invitation(self):
        out = subprocess.run([sys.executable, "-m", "middleware", "invite", "--host", "127.0.0.1", "--port", str(self.port)],
                             cwd=ROOT, env=self.env, capture_output=True, text=True, check=True)
        return out.stdout.strip()

    def kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()


class Network(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.peers = {}
        A = cls.peers["A"] = Peer("A").start()
        wait_for(lambda: A.invitation(), 10, "A's project")
        inv_a = A.invitation()
        _, _, _, cls.key = security.parse_invitation(inv_a)
        cls.peers["B"] = Peer("B").start(inv_a)
        cls.peers["C"] = Peer("C").start(inv_a)
        cls.peers["D"] = Peer("D").start(cls.peers["B"].invitation())
        # E is a volunteer whose CPU is busy: it will hand its work back.
        cls.peers["E"] = Peer("E", MW_FORCE_AVAILABILITY="20", MW_BUSY_AFTER="0.5").start(cls.peers["C"].invitation())
        wait_for(lambda: len(cls.status("A")["sub_peers"]) == 2 and len(cls.status("B")["sub_peers"]) == 1,
                 20, "tree to form")

    @classmethod
    def tearDownClass(cls):
        for p in cls.peers.values():
            p.kill()

    @classmethod
    def ask(cls, name, msg, timeout=None):
        return protocol.request("127.0.0.1", cls.peers[name].port, msg, timeout=timeout, key=cls.key)

    @classmethod
    def status(cls, name):
        return cls.ask(name, {"type": "status"})

    def alive_subs(self, name):
        return sorted(p["mac"] for p in self.status(name)["sub_peers"] if p["alive"])

    # --- the tree --------------------------------------------------------------

    def test_1_tree_and_aggregated_flops(self):
        self.assertEqual(self.alive_subs("A"), ["B", "C"])
        self.assertEqual(self.alive_subs("B"), ["D"])
        self.assertEqual([a["mac"] for a in self.status("D")["ancestors"]], ["B", "A"])
        # B reports the FLOPS of its whole subtree (Eq. 2), so A sees more than B's own.
        def b_reports_subtree():
            b_seen_by_a = [p for p in self.status("A")["sub_peers"] if p["mac"] == "B"][0]["flops"]
            return b_seen_by_a > self.status("B")["flops"] * 1.2
        wait_for(b_reports_subtree, 15, "B's heartbeat to include D")

    def test_2_job_runs_on_every_peer(self):
        reply = self.ask("A", {"type": "submit", "task_type": "count_primes", "params": {"start": 0, "end": 200000}},
                         timeout=120)
        self.assertTrue(reply["ok"], reply)
        self.assertEqual(reply["result"]["count"], 17984)
        self.assertTrue(reply["complete"])
        self.assertEqual(set(reply["participants"]) >= {"A", "B", "C", "D"}, True)
        self.assertIn("rsd_percent", reply)

    def test_3_busy_volunteer_work_is_migrated(self):
        reply = self.ask("C", {"type": "submit", "task_type": "monte_carlo_pi", "params": {"samples": 300000}},
                         timeout=120)
        self.assertTrue(reply["ok"], reply)
        self.assertEqual(reply["result"]["samples"], 300000)  # nothing lost
        self.assertTrue(reply["complete"])
        self.assertIn("E", reply["participants"])  # E got a share...
        import sqlite3
        rows = sqlite3.connect(os.path.join(_tmp, "C.db")).execute(
            "select assigned_mac, status from tasks where task_id=?", (reply["task_id"],)).fetchall()
        self.assertIn(("E", "partial"), rows)       # ...handed it back unfinished...
        self.assertTrue(any(r[1] == "completed" and r[0] != "E" for r in rows[2:]), rows)  # ...and it was migrated

    # --- security ---------------------------------------------------------------

    def test_4_outsider_is_rejected(self):
        with self.assertRaises(security.AuthError):
            protocol.request("127.0.0.1", self.peers["A"].port, {"type": "status"}, key="not-the-project-key")
        with socket.create_connection(("127.0.0.1", self.peers["A"].port)) as s:
            protocol.send_msg(s, {"type": "submit", "task_type": "count_primes", "params": {"start": 0, "end": 9}})
            self.assertIn("unauthorized", protocol.recv_msg(s)["error"])

    def test_5_join_that_would_make_a_loop_is_refused(self):
        # A pretending to join D (A is above D) must be refused.
        reply = self.ask("D", {"type": "join", "mac": "A", "ip": "127.0.0.1", "port": self.peers["A"].port})
        self.assertFalse(reply["ok"])
        self.assertIn("loop", reply["error"])

    # --- churn --------------------------------------------------------------------

    def test_8_failover_to_grandparent(self):
        self.peers["B"].kill()
        wait_for(lambda: "D" in self.alive_subs("A"), 30, "D to rejoin under A")
        self.assertEqual([a["mac"] for a in self.status("D")["ancestors"]], ["A"])

    def test_9_root_failure_reorganises_the_tree(self):
        # A's live sub-peers are now C and D; without A, D joins C (smallest id).
        wait_for(lambda: self.alive_subs("A") == ["C", "D"], 20, "A to know C and D")
        time.sleep(1.5)  # let D receive the sibling list in a heartbeat
        self.peers["A"].kill()
        wait_for(lambda: "D" in self.alive_subs("C"), 30, "D to join C")
        wait_for(lambda: self.status("C")["ancestors"] == [], 30, "C to become the new root")
        reply = self.ask("C", {"type": "submit", "task_type": "count_primes", "params": {"start": 0, "end": 50000}},
                         timeout=120)
        self.assertEqual(reply["result"]["count"], 5133)


if __name__ == "__main__":
    unittest.main()
