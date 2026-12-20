from datetime import datetime
import time

import psutil


def bytes_to_mb(value: int) -> float:
    return round(value / (1024 ** 2), 2)


def collect_processes(top_n: int = 10, interval: float = 1.0) -> dict:
    logical_cores = psutil.cpu_count(logical=True) or 1
    tracked = []

    # 1ª passagem: inicializa o contador interno de CPU de cada processo
    for proc in psutil.process_iter(["pid", "name", "status", "memory_info", "memory_percent"]):
        info = proc.info
        if info["pid"] == 0:  # System Idle Process no Windows
            continue
        try:
            proc.cpu_percent(interval=None)
            tracked.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    time.sleep(interval)

    processes = []
    # 2ª passagem: lê o uso real de CPU nos mesmos objetos após o intervalo
    for proc in tracked:
        try:
            raw_cpu = proc.cpu_percent(interval=None)
            mem_info = proc.info.get("memory_info")
            mem_pct = proc.info.get("memory_percent")
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

        rss_mb = bytes_to_mb(mem_info.rss) if mem_info else 0.0
        processes.append({
            "pid": proc.info["pid"],
            "name": proc.info.get("name") or "Desconhecido",
            "status": proc.info.get("status") or "unknown",
            "cpu_percent": round(raw_cpu / logical_cores, 1),
            "memory_rss_mb": rss_mb,
            "memory_percent": round(mem_pct, 2) if mem_pct is not None else 0.0,
        })

    top_by_memory = sorted(processes, key=lambda p: p["memory_rss_mb"], reverse=True)[:top_n]
    top_by_cpu = sorted(processes, key=lambda p: p["cpu_percent"], reverse=True)[:top_n]

    return {
        "collected_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "total_processes": len(processes),
        "sample_interval_sec": interval,
        "top_by_memory": top_by_memory,
        "top_by_cpu": top_by_cpu,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(collect_processes(), indent=2, ensure_ascii=False))