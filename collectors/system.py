from datetime import datetime
import platform
import time

import psutil


def bytes_to_gb(value: int) -> float:
    return round(value / (1024 ** 3), 2)


def format_uptime(seconds: int) -> str:
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    return f"{days}d {hours}h {minutes}min"


def collect_system_info() -> dict:
    uname = platform.uname()
    boot_ts = psutil.boot_time()
    uptime_seconds = max(0, int(time.time() - boot_ts))
    boot_local = datetime.fromtimestamp(boot_ts).strftime("%d/%m/%Y %H:%M:%S")

    return {
        "hostname": uname.node,
        "os": f"{uname.system} {uname.release}",
        "os_version": uname.version,
        "architecture": uname.machine,
        "processor": uname.processor or "Não identificado",
        "boot_time": boot_local,
        "uptime": format_uptime(uptime_seconds),
        "uptime_seconds": uptime_seconds,
    }


def collect_cpu_info(interval: float = 1.0) -> dict:
    per_core = psutil.cpu_percent(interval=interval, percpu=True)
    overall = round(sum(per_core) / len(per_core), 1) if per_core else 0.0
    freq = psutil.cpu_freq()

    return {
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "usage_percent": overall,
        "per_core_percent": per_core,
        "freq_mhz": round(freq.current, 1) if freq else None,
    }


def collect_memory_info() -> dict:
    mem = psutil.virtual_memory()
    return {
        "total_gb": bytes_to_gb(mem.total),
        "available_gb": bytes_to_gb(mem.available),
        "used_gb": bytes_to_gb(mem.total - mem.available),
        "percent": mem.percent,
    }


def collect_disk_info() -> list[dict]:
    disks = []
    for part in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, FileNotFoundError, OSError):
            continue

        disks.append({
            "device": part.device,
            "mountpoint": part.mountpoint,
            "fstype": part.fstype,
            "total_gb": bytes_to_gb(usage.total),
            "used_gb": bytes_to_gb(usage.used),
            "free_gb": bytes_to_gb(usage.free),
            "percent": usage.percent,
        })
    return disks


def collect_all() -> dict:
    return {
        "collected_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "system": collect_system_info(),
        "cpu": collect_cpu_info(),
        "memory": collect_memory_info(),
        "disks": collect_disk_info(),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(collect_all(), indent=2, ensure_ascii=False))