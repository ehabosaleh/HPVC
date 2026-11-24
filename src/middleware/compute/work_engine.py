"""Work Engine, Work Pool and Result Pool (paper sections 3.2, 3.4, 3.5).

Engine states (Fig. 5):

    HIBERNATED --job received--> RUNNING
    RUNNING  --availability < threshold--> PAUSING
    PAUSING  --availability >= threshold--> RUNNING
    RUNNING  --task completed--> TERMINATED
    PAUSING  --CPU no longer available (busy for BUSY_AFTER)--> TERMINATED
    TERMINATED --result packet ready--> HIBERNATED

A work share is cut into chunks; the engine checks the monitoring routine
between chunks, so it can pause, and when it terminates early the chunks it
did not run are returned as "leftover" work for the super-peer to migrate.
"""
import concurrent.futures
import os
import threading
import time

from middleware import config
from middleware.compute import monitor
from middleware.compute import tasks
from middleware.compute.monitor import Monitor


HIBERNATED = "hibernated"
RUNNING = "running"
PAUSING = "pausing"
TERMINATED = "terminated"

COMPLETED = "completed"   # completion status of a result packet
PARTIAL = "partial"
FAILED = "failed"


def result_packet(task_id, super_peer, results=(), participants=None, execution_time=0.0,
                  status=COMPLETED, leftover=(), error=None, times=None):
    """The Result Packet of section 3.5.

    `times` maps every peer that computed part of the job to its execution
    time, so the peer that received the job can check the scheduler's goal
    that all peers finish together (RSD of the execution times, section 5).
    """
    me = Monitor.get_mac()
    if times is None:
        times = {me: round(execution_time, 4)} if status != FAILED else {}
    return {
        "task_id": task_id,
        "sub_peer": me,                       # identifier of the sub-peer
        "super_peer": super_peer,             # identifier of the super-peer it is routed to
        "participants": participants or [me],  # peers that worked on it
        "execution_time": round(execution_time, 4),
        "status": status,                     # completion status
        "leftover": list(leftover),           # unfinished chunks (for migration)
        "results": list(results),             # raw results of the finished chunks
        "error": error,
        "times": times,
    }


class WorkPool:
    """Holds the job waiting for / being run by the engine.

    A sub-peer receives only one job at a time, so the pool has a single slot
    that is not replaced until the current job is completed.
    """

    def __init__(self):
        self._slot = threading.Semaphore(1)
        self.current = None

    def put(self, job):
        self._slot.acquire()
        self.current = job

    def release(self):
        self.current = None
        self._slot.release()


class ResultPool:
    """Result packets kept until they are sent to the super-peer (or read by the GUI)."""

    def __init__(self, keep=100):
        self._lock = threading.Lock()
        self._packets = []
        self._keep = keep

    def add(self, packet):
        with self._lock:
            self._packets.append(packet)
            del self._packets[:-self._keep]

    def recent(self):
        with self._lock:
            return list(self._packets)


class WorkEngine:
    def __init__(self):
        self.state = HIBERNATED
        self.work_pool = WorkPool()
        self.result_pool = ResultPool()
        self._executor = None

    def _pool(self):
        if self._executor is None:
            self._executor = concurrent.futures.ProcessPoolExecutor(max_workers=os.cpu_count() or 1)
        return self._executor

    def _run_batch(self, run, batch):
        try:
            return list(self._pool().map(run, batch))
        except Exception:
            # e.g. process pools unavailable on this platform: run in-thread
            return [run(p) for p in batch]

    def execute(self, task_type, task_id, super_peer, params=None, chunks=None):
        """Run one job and return its result packet.

        Either `params` (a whole share, cut into chunks here) or `chunks`
        (already-cut leftover work migrated from another peer) is given.
        """
        spec = tasks.get(task_type)
        cores = Monitor.core_count(True)
        if chunks is None:
            chunks = spec["split"](params, [1] * (cores * config.CHUNKS_PER_CORE))
        chunks = list(chunks)

        self.work_pool.put({"task_id": task_id, "task_type": task_type, "chunks": len(chunks)})
        try:
            routine = monitor.ROUTINE
            self.state = RUNNING
            start = time.monotonic()
            results, done = [], 0
            while done < len(chunks):
                if routine is not None and not routine.is_available():
                    if routine.is_busy():
                        break                      # PAUSING -> TERMINATED
                    self.state = PAUSING
                    time.sleep(config.PAUSE_POLL)
                    routine.sample()
                    continue
                self.state = RUNNING
                batch = chunks[done:done + cores]
                results.extend(self._run_batch(spec["run"], batch))
                done += len(batch)
            self.state = TERMINATED
            leftover = chunks[done:]
            packet = result_packet(task_id, super_peer, results,
                                   execution_time=time.monotonic() - start,
                                   status=COMPLETED if not leftover else PARTIAL,
                                   leftover=leftover)
            self.result_pool.add(packet)
            return packet
        finally:
            self.state = HIBERNATED
            self.work_pool.release()


# One engine per peer.
ENGINE = WorkEngine()
