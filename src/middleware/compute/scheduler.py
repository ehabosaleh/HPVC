"""Global scheduler of a super-peer (paper Saleh, E., Shastry, C. A new approach for global task scheduling in volunteer computing systems. Int. j. inf. tecnol. 15, 239–247 (2023). https://doi.org/10.1007/s41870-022-01090-w).

For a super-peer i with live sub-peers j = 1..n:

    (1) FLOPS_local_i = FLOPS_peak_i x a_i x c_i
    (2) FLOPS_total_i = FLOPS_local_i + sum_j FLOPS_j
    (3) FLOPS_load'   = est_flop_count / FLOPS_total_i
    (5) FLOPS_load_i  = FLOPS_load' x FLOPS_local_i

so every peer gets a share proportional to its available FLOPS and all of
them should finish at about the same time (FLOPS_load' seconds). A sub-peer
that is itself a super-peer reports the total of its subtree (Eq. 2 applied
recursively) and splits its share again with the same rule.

Result packets from the peers are gathered in the result pool. Work a peer
could not finish (its "leftover", or its whole share if it failed) is
migrated to the peers that completed their part. If nobody here can take
it, the leftover is passed up to this peer's own super-peer.
"""
import concurrent.futures
import json
import statistics
import threading
import time
import uuid

from middleware import config
from middleware.compute import tasks
from middleware.compute import work_engine
from middleware.compute.monitor import Monitor
from middleware.network import protocol
from middleware.storage import db
from middleware.storage import register


MIGRATION_ROUNDS = 3


class ServerWorkPool:
    """Work pool of the server version: jobs waiting for the scheduler."""

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs = {}

    def add(self, task_id, task_type, params):
        with self._lock:
            self._jobs[task_id] = {"task_id": task_id, "task_type": task_type, "params": params,
                                   "status": "queued", "submitted": time.time()}

    def set_status(self, task_id, status, result=None):
        with self._lock:
            if task_id in self._jobs:
                self._jobs[task_id]["status"] = status
                if result is not None:
                    self._jobs[task_id]["result"] = result

    def jobs(self):
        with self._lock:
            return [dict(j) for j in self._jobs.values()]


WORK_POOL = ServerWorkPool()
_job_slot = threading.Lock()  # the scheduler handles one primary task at a time


def _record(task_id, unit_id, task_type, params, assigned, status, result=None):
    db.execute("delete from tasks where task_id=%s and unit_id=%s", (task_id, unit_id))
    db.execute("insert into tasks(task_id,unit_id,task_type,params,assigned_mac,status,result,submitted_at,finished_at) "
               "values(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
               (task_id, unit_id, task_type, json.dumps(params), assigned, status,
                None if result is None else json.dumps(result), db.now(),
                db.now() if status not in ("running",) else None))


def workers(path=()):
    """This peer (Eq. 1) and its live sub-peers with their reported FLOPS.

    Sub-peers already on the task's path are skipped (loop guard).
    """
    me = {"mac": Monitor.get_mac(), "flops": Monitor.available_flops(), "local": True}
    return [me] + [dict(p, local=False) for p in register.sub_peers() if p["mac"] not in path]


def plan(task_type, params, peers):
    """Apply Eqs. (2), (3) and (5): the share and FLOPS load of each peer."""
    spec = tasks.get(task_type)
    est_flop_count = spec["est_flops"](params)
    flops_total = sum(p["flops"] for p in peers)                    # Eq. (2)
    load_prime = est_flop_count / flops_total if flops_total else 0  # Eq. (3)
    shares = spec["split"](params, [p["flops"] for p in peers])
    return [{"peer": p, "params": s, "flops_load": load_prime * p["flops"]}  # Eq. (5)
            for p, s in zip(peers, shares)], load_prime


def _dispatch(peer, task_type, task_id, super_peer, params=None, chunks=None, path=()):
    """Send work to one peer and return its result packet."""
    if peer["local"]:
        return work_engine.ENGINE.execute(task_type, task_id, super_peer, params=params, chunks=chunks)
    msg = {"type": "task", "task_id": task_id, "task_type": task_type, "super_peer": Monitor.get_mac(),
           "path": list(path) + [Monitor.get_mac()]}
    if chunks is not None:
        msg["chunks"] = chunks
    else:
        msg["params"] = params
    reply = protocol.request(peer["ip"], peer["port"], msg, timeout=config.TASK_TIMEOUT)
    if reply.get("type") != "result":
        raise RuntimeError(reply.get("error", "bad reply from %s" % peer["mac"]))
    packet = reply["packet"]
    if packet.get("status") == work_engine.FAILED:
        raise RuntimeError(packet.get("error") or "peer %s failed" % peer["mac"])
    return packet


def run_units(task_type, task_id, super_peer=None, params=None, chunks=None, path=()):
    """Run work on this subtree and return one aggregated result packet."""
    me = Monitor.get_mac()
    start = time.monotonic()
    if chunks is not None:
        # Migrated leftover work is executed here, not redistributed.
        return work_engine.ENGINE.execute(task_type, task_id, super_peer, chunks=chunks)

    peers = workers(path)
    assignments, _ = plan(task_type, params, peers)
    results, participants, leftover, times = [], set(), [], {}
    healthy = []

    def collect(peer, unit_id, unit_params, fut):
        try:
            packet = fut.result()
        except Exception as e:
            _record(task_id, unit_id, task_type, unit_params, peer["mac"], "failed", {"error": str(e)})
            leftover.append(unit_params)  # the whole share must be migrated
            return
        work_engine.ENGINE.result_pool.add(packet)
        results.extend(packet["results"])
        participants.update(packet["participants"])
        leftover.extend(packet["leftover"])
        for mac, t in packet.get("times", {}).items():
            times[mac] = round(times.get(mac, 0) + t, 4)
        _record(task_id, unit_id, task_type, unit_params, peer["mac"], packet["status"],
                {"execution_time": packet["execution_time"], "participants": packet["participants"]})
        if packet["status"] == work_engine.COMPLETED:
            healthy.append(peer)

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(peers)) as ex:
        futures = {}
        for unit_id, a in enumerate(assignments):
            _record(task_id, unit_id, task_type, a["params"], a["peer"]["mac"], "running",
                    {"flops_load": a["flops_load"]})
            futures[ex.submit(_dispatch, a["peer"], task_type, task_id, me,
                                params=a["params"], path=path)] = (unit_id, a)
        for fut in concurrent.futures.as_completed(futures):
            unit_id, a = futures[fut]
            collect(a["peer"], unit_id, a["params"], fut)

        # Task migration: hand leftover chunks to the peers that completed.
        unit_id = len(assignments)
        for _ in range(MIGRATION_ROUNDS):
            if not leftover or not healthy:
                break
            pending, leftover[:] = list(leftover), []
            targets, healthy[:] = list(healthy), []
            counts = tasks.proportional(len(pending), [p["flops"] for p in targets])
            futures, pos = {}, 0
            for peer, n in zip(targets, counts):
                if n == 0:
                    healthy.append(peer)
                    continue
                group = pending[pos:pos + n]
                pos += n
                _record(task_id, unit_id, task_type, {"migrated_chunks": len(group)}, peer["mac"], "running")
                futures[ex.submit(_dispatch, peer, task_type, task_id, me, chunks=group, path=path)] = (unit_id, peer, group)
                unit_id += 1
            for fut in concurrent.futures.as_completed(futures):
                uid, peer, group = futures[fut]
                if fut.exception() is not None:
                    leftover.extend(group)  # try again with the other peers
                    _record(task_id, uid, task_type, {"migrated_chunks": len(group)}, peer["mac"], "failed",
                            {"error": str(fut.exception())})
                else:
                    collect(peer, uid, {"migrated_chunks": len(group)}, fut)

    return work_engine.result_packet(
        task_id, super_peer, results, participants=sorted(participants) or [me],
        execution_time=time.monotonic() - start,
        status=work_engine.COMPLETED if not leftover else work_engine.PARTIAL,
        leftover=leftover, times=times)


def run_job(task_type, params):
    """A primary task submitted to this peer: schedule it and merge the result."""
    spec = tasks.get(task_type)
    task_id = uuid.uuid4().hex[:12]
    WORK_POOL.add(task_id, task_type, params)
    with _job_slot:
        WORK_POOL.set_status(task_id, "running")
        packet = run_units(task_type, task_id, params=params)
        if packet["leftover"]:
            # Nobody in this subtree could finish it: run what is left here.
            extra = work_engine.ENGINE.execute(task_type, task_id, None, chunks=packet["leftover"])
            packet["results"].extend(extra["results"])
            packet["leftover"] = extra["leftover"]
            for mac, t in extra["times"].items():
                packet["times"][mac] = round(packet["times"].get(mac, 0) + t, 4)
        final = {"task_id": task_id, "task_type": task_type,
                 "result": spec["merge"](params, packet["results"]),
                 "participants": packet["participants"],
                 "execution_time": round(packet["execution_time"], 3),
                 "complete": not packet["leftover"],
                 "peer_times": packet["times"],
                 "rsd_percent": rsd_percent(packet["times"].values())}
        WORK_POOL.set_status(task_id, "done" if final["complete"] else "partial", final["result"])
        return final


def rsd_percent(values):
    """Relative standard deviation in percent (paper, Figs. 9 and 10)."""
    values = [v for v in values if v is not None]
    if len(values) < 2 or statistics.mean(values) == 0:
        return 0.0
    return round(100 * statistics.pstdev(values) / statistics.mean(values), 2)


def recent_tasks(limit=50):
    return db.execute("select task_id, unit_id, task_type, assigned_mac, status, result, submitted_at "
                      "from tasks order by submitted_at desc, task_id, unit_id limit %s", (limit,), fetch="all")
