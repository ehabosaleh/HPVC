"""Unit tests for the parts that need no network: task splitting, the
scheduler equations, message signing and invitations.

    python -m unittest discover -s tests      (or: pytest)
"""
import os
import sys
import tempfile
import unittest

_tmp = tempfile.mkdtemp()
os.environ.update(MW_DB_BACKEND="sqlite", MW_SQLITE_PATH=os.path.join(_tmp, "unit.db"), MW_NODE_ID="unit")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from middleware.compute import scheduler, tasks  # noqa: E402
from middleware.network import security  # noqa: E402


class ProportionalSplit(unittest.TestCase):
    def test_parts_sum_to_total(self):
        for total in (0, 1, 7, 1000, 12345):
            for weights in ([1], [1, 1, 1], [5, 0, 2.5], [0, 0], [0.1, 300]):
                parts = tasks.proportional(total, weights)
                self.assertEqual(sum(parts), total)
                self.assertEqual(len(parts), len(weights))

    def test_shares_follow_weights(self):
        self.assertEqual(tasks.proportional(100, [3, 1]), [75, 25])

    def test_zero_weights_split_evenly(self):
        self.assertEqual(tasks.proportional(10, [0, 0]), [5, 5])


class TaskTypes(unittest.TestCase):
    def test_count_primes_split_merge_matches_direct(self):
        spec = tasks.get("count_primes")
        params = {"start": 0, "end": 5000}
        direct = spec["run"](params)["count"]
        units = spec["split"](params, [1, 2, 3, 0.5])
        self.assertEqual(units[0]["start"], 0)
        self.assertEqual(units[-1]["end"], 5000)
        merged = spec["merge"](params, [spec["run"](u) for u in units])
        self.assertEqual(merged["count"], direct)
        self.assertEqual(direct, 669)

    def test_pi_counts_every_sample(self):
        spec = tasks.get("monte_carlo_pi")
        params = {"samples": 20000}
        units = spec["split"](params, [1, 1, 2])
        merged = spec["merge"](params, [spec["run"](u) for u in units])
        self.assertEqual(merged["samples"], 20000)
        self.assertAlmostEqual(merged["pi"], 3.14, delta=0.1)

    def test_unknown_task_type(self):
        with self.assertRaises(ValueError):
            tasks.get("rm -rf")


class SchedulerEquations(unittest.TestCase):
    def test_plan_applies_eq_3_and_5(self):
        peers = [{"mac": "a", "flops": 30.0, "local": True},
                 {"mac": "b", "flops": 10.0, "local": False}]
        params = {"samples": 4000}
        assignments, load_prime = scheduler.plan("monte_carlo_pi", params, peers)
        est = tasks.get("monte_carlo_pi")["est_flops"](params)
        self.assertAlmostEqual(load_prime, est / 40.0)                          # Eq. (3)
        self.assertAlmostEqual(assignments[0]["flops_load"], load_prime * 30)   # Eq. (5)
        self.assertEqual([a["params"]["samples"] for a in assignments], [3000, 1000])

    def test_rsd(self):
        self.assertEqual(scheduler.rsd_percent([2, 2, 2]), 0.0)
        self.assertEqual(scheduler.rsd_percent([1]), 0.0)
        self.assertAlmostEqual(scheduler.rsd_percent([1, 3]), 50.0)


class Security(unittest.TestCase):
    def setUp(self):
        security.create_project("unit")

    def test_sign_and_verify(self):
        msg = security.sign({"type": "status"})
        self.assertIs(security.verify(msg), msg)

    def test_tampered_message_rejected(self):
        msg = security.sign({"type": "submit", "task_type": "count_primes", "params": {"start": 0, "end": 10}})
        msg["params"]["end"] = 10 ** 12
        with self.assertRaises(security.AuthError):
            security.verify(msg)

    def test_wrong_key_rejected(self):
        msg = security.sign({"type": "status"}, key="someone-else")
        with self.assertRaises(security.AuthError):
            security.verify(msg)

    def test_unsigned_rejected(self):
        with self.assertRaises(security.AuthError):
            security.verify({"type": "status"})

    def test_expired_rejected(self):
        msg = security.sign({"type": "status"})
        msg["ts"] -= 10 * security.MAX_CLOCK_SKEW
        msg["auth"] = security._digest(security.project()[1], msg)
        with self.assertRaises(security.AuthError):
            security.verify(msg)

    def test_invitation_round_trip(self):
        inv = security.make_invitation("10.1.2.3", 5050)
        host, port, project_id, key = security.parse_invitation(inv)
        self.assertEqual((host, port), ("10.1.2.3", 5050))
        self.assertEqual((project_id, key), security.project())

    def test_bad_invitation(self):
        with self.assertRaises(security.AuthError):
            security.parse_invitation("hello")


if __name__ == "__main__":
    unittest.main()
