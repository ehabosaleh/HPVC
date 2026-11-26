import os

DB_BACKEND = os.environ.get("MW_DB_BACKEND", "mysql")
DB_HOST = os.environ.get("MW_DB_HOST", "127.0.0.1")
DB_USER = os.environ.get("MW_DB_USER", "root")
DB_PASSWORD = os.environ.get("MW_DB_PASSWORD", "password")
DB_NAME = os.environ.get("MW_DB_NAME", "ServerDB")
SQLITE_PATH = os.environ.get("MW_SQLITE_PATH", "middleware.db")

PORT = int(os.environ.get("MW_PORT", "5050"))
SOCKET_TIMEOUT = float(os.environ.get("MW_SOCKET_TIMEOUT", "10"))
TASK_TIMEOUT = float(os.environ.get("MW_TASK_TIMEOUT", "600"))


HEARTBEAT_INTERVAL = float(os.environ.get("MW_HEARTBEAT_INTERVAL", "30"))
STALE_AFTER = float(os.environ.get("MW_STALE_AFTER", "90"))


NODE_ID = os.environ.get("MW_NODE_ID")
ADVERTISE_IP = os.environ.get("MW_ADVERTISE_IP")

MONITOR_INTERVAL = float(os.environ.get("MW_MONITOR_INTERVAL", "60"))
AVAILABILITY_THRESHOLD = float(os.environ.get("MW_AVAILABILITY_THRESHOLD", "50"))
BUSY_AFTER = float(os.environ.get("MW_BUSY_AFTER", "600"))
PAUSE_POLL = float(os.environ.get("MW_PAUSE_POLL", "5"))

CHUNKS_PER_CORE = int(os.environ.get("MW_CHUNKS_PER_CORE", "4"))

FORCE_AVAILABILITY = os.environ.get("MW_FORCE_AVAILABILITY")

PRUNE_AFTER = float(os.environ.get("MW_PRUNE_AFTER", str(5 * STALE_AFTER)))

FAILOVER_AFTER = float(os.environ.get("MW_FAILOVER_AFTER", str(2 * STALE_AFTER)))
MIN_FREE_RAM = float(os.environ.get("MW_MIN_FREE_RAM", "10"))
