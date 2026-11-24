"""Central configuration for the middleware.

Every value can be overridden with an environment variable so the same code
runs on every volunteer machine without editing source files.
"""
import os


# --- database -------------------------------------------------------------
# DB_BACKEND is "mysql" (default, as in the original design) or "sqlite"
# (handy for local testing / volunteers without a MySQL server).
DB_BACKEND = os.environ.get("MW_DB_BACKEND", "mysql")
DB_HOST = os.environ.get("MW_DB_HOST", "127.0.0.1")
DB_USER = os.environ.get("MW_DB_USER", "root")
DB_PASSWORD = os.environ.get("MW_DB_PASSWORD", "password")
DB_NAME = os.environ.get("MW_DB_NAME", "ServerDB")
SQLITE_PATH = os.environ.get("MW_SQLITE_PATH", "middleware.db")

# --- networking -----------------------------------------------------------
PORT = int(os.environ.get("MW_PORT", "5050"))
SOCKET_TIMEOUT = float(os.environ.get("MW_SOCKET_TIMEOUT", "10"))
TASK_TIMEOUT = float(os.environ.get("MW_TASK_TIMEOUT", "600"))

# --- liveness -------------------------------------------------------------
# How often a sub-peer re-reports its resources to its super-peer(s).
HEARTBEAT_INTERVAL = float(os.environ.get("MW_HEARTBEAT_INTERVAL", "30"))
# A sub-peer that has not reported for this long is considered offline.
STALE_AFTER = float(os.environ.get("MW_STALE_AFTER", "90"))

# --- identity -------------------------------------------------------------
# Optional override of the node identity (defaults to the MAC address).
# Needed when several peers run on the same machine for testing.
NODE_ID = os.environ.get("MW_NODE_ID")
# Optional override of the advertised IP (defaults to the local IP).
ADVERTISE_IP = os.environ.get("MW_ADVERTISE_IP")

# --- monitoring routine & work engine (paper, sections 3.2 and 3.6) ---------
# The monitor samples CPU/RAM every MONITOR_INTERVAL seconds.
MONITOR_INTERVAL = float(os.environ.get("MW_MONITOR_INTERVAL", "60"))
# Below this CPU availability (percent) the work engine pauses.
AVAILABILITY_THRESHOLD = float(os.environ.get("MW_AVAILABILITY_THRESHOLD", "50"))
# Unavailable for this long -> the engine terminates and returns leftover work.
BUSY_AFTER = float(os.environ.get("MW_BUSY_AFTER", "600"))
# How often a paused engine re-checks availability.
PAUSE_POLL = float(os.environ.get("MW_PAUSE_POLL", "5"))
# Each work share is cut into this many chunks per core, so the engine can
# pause between chunks and hand back unfinished chunks as leftover work.
CHUNKS_PER_CORE = int(os.environ.get("MW_CHUNKS_PER_CORE", "4"))
# Pin the measured CPU availability (percent) to simulate a busy or idle
# volunteer, e.g. to demo pausing and task migration. Unset in production.
FORCE_AVAILABILITY = os.environ.get("MW_FORCE_AVAILABILITY")

# --- churn / fault tolerance ---------------------------------------------------
# Offline sub-peers are shown as offline, and only deleted after PRUNE_AFTER.
PRUNE_AFTER = float(os.environ.get("MW_PRUNE_AFTER", str(5 * STALE_AFTER)))
# A super-peer unreachable for this long is abandoned: the sub-peer rejoins
# higher up the tree (or a sibling) so its subtree is not cut off.
FAILOVER_AFTER = float(os.environ.get("MW_FAILOVER_AFTER", str(2 * STALE_AFTER)))
# Below this free RAM (percent) the machine counts as unavailable too.
MIN_FREE_RAM = float(os.environ.get("MW_MIN_FREE_RAM", "10"))
