import socket
import threading
import time
import uuid

import psutil

from middleware import config


class Monitor():
    """Measures the resources this volunteer machine can offer."""
    cpu_list_0 = 'https://boinc.bakerlab.org/rosetta/cpu_list.php'
    cpu_list_1 = 'https://setiathome.berkeley.edu/cpu_list.php'
    DEFAULT_PEAK_FLOPS = 50
    _peak_flops_cache = None

    @classmethod
    def cpu_usage(cls):
        return psutil.cpu_percent(interval=0.2)

    @classmethod
    def foreign_cpu_usage(cls, interval=0.5):
        """CPU usage (percent of the machine) by everything except the middleware.

        The middleware's own work must not count as load, or the work engine
        would pause itself as soon as it starts computing.
        """
        def own_times():
            me = psutil.Process()
            times = {}
            for p in [me] + me.children(recursive=True):
                try:
                    t = p.cpu_times()
                    times[p.pid] = t.user + t.system
                except psutil.Error:
                    pass
            return times
        before = own_times()
        start = time.monotonic()
        total = psutil.cpu_percent(interval=interval)
        elapsed = time.monotonic() - start
        after = own_times()
        own_seconds = sum(after[pid] - before[pid] for pid in after if pid in before)
        own = 100.0 * own_seconds / (elapsed * (psutil.cpu_count() or 1))
        return max(0.0, min(100.0, total - own))

    @classmethod
    def cpu_availability(cls):
        """Percent of the CPU this volunteer can give (paper: a x 100)."""
        if ROUTINE is not None and ROUTINE.last_availability is not None:
            return ROUTINE.last_availability
        return 100 - cls.foreign_cpu_usage()

    @classmethod
    def core_count(cls, logical):
        return psutil.cpu_count(logical) or 1

    @classmethod
    def cpu_frequency(cls):
        freq = psutil.cpu_freq()
        if freq is None:
            return 0
        return freq[2] or freq[0]

    @classmethod
    def get_mac(cls):
        # MW_NODE_ID lets several peers run on one machine (for testing).
        return config.NODE_ID or hex(uuid.getnode())

    @classmethod
    def get_available_ram(cls):
        return 100 - psutil.virtual_memory()[2]

    @classmethod
    def get_public_ip(cls):
        try:
            from requests import get
            return get('https://api.ipify.org', timeout=5).text
        except Exception:
            return ""

    @classmethod
    def get_local_ip(cls):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # No packet is sent: connecting a UDP socket only selects the route.
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"
        finally:
            s.close()

    @classmethod
    def get_advertised_ip(cls):
        """The IP other peers should use to reach this one."""
        return config.ADVERTISE_IP or cls.get_local_ip()

    @classmethod
    def peak_flops(cls):
        """Per-core peak GFLOPS of this CPU, looked up in the BOINC CPU list.

        The lookup is done once and cached; if it fails (offline, missing
        pandas, unknown CPU) a default value is used.
        """
        if cls._peak_flops_cache is not None:
            return cls._peak_flops_cache
        peak_flops = cls.DEFAULT_PEAK_FLOPS
        try:
            import cpuinfo
            import pandas
            cpu_model = cpuinfo.get_cpu_info()['brand_raw']
            table = pandas.read_html(cls.cpu_list_0)[0].to_numpy()
            for row in table:
                if cpu_model in str(row[0]):
                    peak_flops = float(row[3])
                    break
        except Exception:
            pass
        cls._peak_flops_cache = peak_flops
        return peak_flops

    @classmethod
    def available_flops(cls):
        # Eq. (1): FLOPS_local = FLOPS_peak x a x c
        return (cls.cpu_availability() * cls.peak_flops() * cls.core_count(False)) / 100

    @classmethod
    def snapshot(cls):
        """Resources reported to the super-peer in one message."""
        return {
            "flops": round(cls.available_flops(), 3),
            "ram": round(cls.get_available_ram(), 2),
            "cores": cls.core_count(False),
        }


class MonitoringRoutine(threading.Thread):
    """Background thread of section 3.6.

    Samples CPU and RAM every MONITOR_INTERVAL seconds. The CPU counts as
    available while its availability is at or above AVAILABILITY_THRESHOLD
    (50 %) and at least MIN_FREE_RAM percent of RAM is free; the device
    declares itself busy once it has been unavailable for
    BUSY_AFTER seconds (ten minutes). The work engine reads both states.
    """

    def __init__(self):
        super().__init__(name="mw-monitor", daemon=True)
        self._lock = threading.Lock()
        self._halt = threading.Event()
        self.last_availability = None
        self.last_ram = None
        self.unavailable_since = None
        self.available = True
        # Tests and demos can pin the availability to a fixed value.
        self.forced_availability = None

    def sample(self):
        availability = self.forced_availability
        if availability is None:
            availability = 100 - Monitor.foreign_cpu_usage()
        ram = Monitor.get_available_ram()
        ok = availability >= config.AVAILABILITY_THRESHOLD and ram >= config.MIN_FREE_RAM
        with self._lock:
            self.last_availability = availability
            self.last_ram = ram
            self.available = ok
            if ok:
                self.unavailable_since = None
            elif self.unavailable_since is None:
                self.unavailable_since = time.monotonic()
        return availability

    def is_available(self):
        """CPU availability above the threshold and enough free RAM."""
        with self._lock:
            return self.available

    def is_busy(self):
        """Unavailable for longer than BUSY_AFTER: stop and hand work back."""
        with self._lock:
            return (self.unavailable_since is not None
                    and time.monotonic() - self.unavailable_since >= config.BUSY_AFTER)

    def run(self):
        while not self._halt.is_set():
            self.sample()
            self._halt.wait(config.MONITOR_INTERVAL)

    def stop(self):
        self._halt.set()


# The running routine, set by start_routine(); None until the peer starts.
ROUTINE = None


def start_routine():
    global ROUTINE
    if ROUTINE is None:
        ROUTINE = MonitoringRoutine()
        if config.FORCE_AVAILABILITY is not None:
            ROUTINE.forced_availability = float(config.FORCE_AVAILABILITY)
        ROUTINE.sample()
        ROUTINE.start()
    return ROUTINE
