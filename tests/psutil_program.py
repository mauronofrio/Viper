"""psutil: the same answers about the machine and about this process."""
import os
import tempfile

import psutil

print(psutil.__version__, psutil.cpu_count(), psutil.cpu_count(logical=False), psutil.virtual_memory().total)
def show(f, *a):
    try: r = f(*a)
    except Exception as e: print(type(e).__name__, str(e).replace(str(os.getpid()), "PID")); return
    print(getattr(f, "__name__", f), type(r).__name__, len(r) > 0 if hasattr(r, "__len__") else r is not None)
for f in (psutil.virtual_memory, psutil.swap_memory, psutil.cpu_times, psutil.cpu_stats, psutil.cpu_freq, psutil.disk_partitions, psutil.disk_io_counters, psutil.net_io_counters, psutil.net_if_addrs, psutil.net_if_stats, psutil.pids, psutil.users, psutil.boot_time, psutil.getloadavg): show(f)
print(psutil.cpu_times()._fields, psutil.virtual_memory()._fields, sorted(psutil.net_if_addrs()), round(psutil.boot_time()), psutil.disk_partitions(), psutil.disk_usage("C:\\" if os.name == "nt" else "/").total)
p = psutil.Process()
print(p.pid == os.getpid(), p.ppid() == os.getppid(), p.is_running(), p.status() in ("running", "sleeping"), p.username() != "", p.cwd() == os.getcwd(), p.num_threads() > 0, p.create_time() > 1e9)
for n in ("name", "exe", "cmdline", "cpu_times", "memory_info", "memory_full_info", "memory_percent", "threads", "environ", "nice", "ionice", "io_counters", "num_handles", "cpu_affinity", "memory_maps", "net_connections", "children", "parent", "num_ctx_switches", "username"): 
    if hasattr(p, n): show(getattr(p, n))
print(p.memory_info()._fields, p.environ()["PATH"] == os.environ["PATH"], p.cpu_affinity(), p.nice())
for bad in (lambda: psutil.Process(999999), lambda: psutil.Process(-1), lambda: psutil.disk_usage("Z:\\nothing\\x"), lambda: p.cpu_affinity([9999])): show(bad)
print(psutil.pid_exists(os.getpid()), psutil.pid_exists(999999), sum(1 for _ in psutil.process_iter(["pid", "name"])) > 5)
print(psutil.cpu_percent(interval=0.1) >= 0, len(psutil.cpu_percent(interval=0.05, percpu=True)) == psutil.cpu_count(), p.as_dict(["pid", "name"])["pid"] == p.pid)
with tempfile.NamedTemporaryFile(suffix=".viper") as t:       # the process may have others open: those of the system differ
    print([os.path.samefile(f.path, t.name) for f in p.open_files() if f.path.endswith(".viper")])
