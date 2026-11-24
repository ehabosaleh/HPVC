"""Task types a volunteer can run.

Peers only execute task types registered here: a volunteer never runs code
it received over the network. (The paper suggests exec() for the work
engine; that would let any peer take over every volunteer's machine, so a
registry of known task types is used until a real sandbox/VM exists.)
Each task type knows how to
  est_flops(params)      -> estimated floating point operations (est_flop_count),
  split(params, weights) -> list of params, one per work unit,
  run(params)            -> result of one work unit,
  merge(params, results) -> final result.
Weights are proportional to each worker's available FLOPS, so faster peers
get bigger shares of the work.

To add a new kind of job, write the four functions and register it in
TASK_TYPES.
"""
import math
import random


def proportional(total, weights):
    """Split the integer `total` into parts proportional to `weights`."""
    weights = [max(float(w), 0.0) for w in weights]
    if sum(weights) <= 0:
        weights = [1.0] * len(weights)
    wsum = sum(weights)
    parts = [int(total * w / wsum) for w in weights]
    for i in range(total - sum(parts)):  # hand out the rounding remainder
        parts[i % len(parts)] += 1
    return parts


# --- Monte-Carlo estimate of pi ------------------------------------------

def _pi_flops(params):
    return 10 * int(params["samples"])  # ~10 operations per random point


def _pi_split(params, weights):
    return [{"samples": n} for n in proportional(int(params["samples"]), weights)]


def _pi_run(params):
    rnd = random.Random()
    hits = 0
    for _ in range(int(params["samples"])):
        x, y = rnd.random(), rnd.random()
        if x * x + y * y <= 1.0:
            hits += 1
    return {"hits": hits, "samples": int(params["samples"])}


def _pi_merge(params, results):
    hits = sum(r["hits"] for r in results)
    samples = sum(r["samples"] for r in results)
    return {"pi": 4.0 * hits / samples if samples else None, "samples": samples}


# --- count primes in [start, end) ----------------------------------------

def _primes_flops(params):
    start, end = int(params["start"]), int(params["end"])
    return max(end - start, 0) * (math.isqrt(max(end, 1)) // 2 + 1)  # trial divisions


def _primes_split(params, weights):
    start, end = int(params["start"]), int(params["end"])
    units, lo = [], start
    for n in proportional(end - start, weights):
        units.append({"start": lo, "end": lo + n})
        lo += n
    return units


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def _primes_run(params):
    return {"count": sum(1 for n in range(int(params["start"]), int(params["end"])) if _is_prime(n))}


def _primes_merge(params, results):
    return {"count": sum(r["count"] for r in results),
            "range": [int(params["start"]), int(params["end"])]}


TASK_TYPES = {
    "monte_carlo_pi": {"est_flops": _pi_flops, "split": _pi_split, "run": _pi_run, "merge": _pi_merge,
                       "example": {"samples": 1000000}},
    "count_primes": {"est_flops": _primes_flops, "split": _primes_split, "run": _primes_run, "merge": _primes_merge,
                     "example": {"start": 0, "end": 200000}},
}


def get(task_type):
    if task_type not in TASK_TYPES:
        raise ValueError("unknown task type %r (known: %s)" % (task_type, ", ".join(TASK_TYPES)))
    return TASK_TYPES[task_type]
