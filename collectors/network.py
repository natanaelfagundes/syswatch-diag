from datetime import datetime
import socket

import psutil


DUPLEX_MAP = {
    psutil.NIC_DUPLEX_FULL: "full",
    psutil.NIC_DUPLEX_HALF: "half",
    psutil.NIC_DUPLEX_UNKNOWN: "unknown",
}


def bytes_to_mb(value: int) -> float:
    return round(value / (1024 ** 2), 2)


def _format_family(family: int) -> str:
    if family == socket.AF_INET:
        return "IPv4"
    if family == socket.AF_INET6:
        return "IPv6"
    if family == psutil.AF_LINK:
        return "MAC"
    return str(family)


def _format_addr(addr) -> str:
    if not addr:
        return ""
    return f"{addr.ip}:{addr.port}"


def _build_process_name_map() -> dict[int, str]:
    names = {}
    for proc in psutil.process_iter(["pid", "name"]):
        pid = proc.info.get("pid")
        name = proc.info.get("name")
        if pid is not None and name:
            names[pid] = name
    return names


def collect_interfaces() -> list[dict]:
    addrs_map = psutil.net_if_addrs()
    stats_map = psutil.net_if_stats()
    io_map = psutil.net_io_counters(pernic=True) or {}

    interfaces = []
    for name, addrs in addrs_map.items():
        stats = stats_map.get(name)
        io = io_map.get(name)

        formatted_addrs = [
            {
                "type": _format_family(addr.family),
                "address": addr.address,
                "netmask": addr.netmask,
            }
            for addr in addrs
        ]

        interfaces.append({
            "name": name,
            "is_up": stats.isup if stats else False,
            "speed_mbps": stats.speed if stats else 0,
            "mtu": stats.mtu if stats else 0,
            "duplex": DUPLEX_MAP.get(stats.duplex, "unknown") if stats else "unknown",
            "addresses": formatted_addrs,
            "io": {
                "sent_mb": bytes_to_mb(io.bytes_sent),
                "recv_mb": bytes_to_mb(io.bytes_recv),
                "packets_sent": io.packets_sent,
                "packets_recv": io.packets_recv,
                "errin": io.errin,
                "errout": io.errout,
                "dropin": io.dropin,
                "dropout": io.dropout,
            } if io else None,
        })

    return interfaces


def collect_traffic_totals() -> dict | None:
    io = psutil.net_io_counters(pernic=False)
    if not io:
        return None

    return {
        "sent_mb": bytes_to_mb(io.bytes_sent),
        "recv_mb": bytes_to_mb(io.bytes_recv),
        "packets_sent": io.packets_sent,
        "packets_recv": io.packets_recv,
        "errin": io.errin,
        "errout": io.errout,
        "dropin": io.dropin,
        "dropout": io.dropout,
    }


def collect_connections(limit: int = 25) -> dict:
    proc_names = _build_process_name_map()
    fallback_used = False

    try:
        raw_conns = [(conn, conn.pid) for conn in psutil.net_connections(kind="inet")]
    except psutil.AccessDenied:
        fallback_used = True
        raw_conns = []
        for proc in psutil.process_iter(["pid"]):
            pid = proc.info.get("pid")
            try:
                for conn in proc.net_connections(kind="inet"):
                    raw_conns.append((conn, pid))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    listening = []
    established = []
    udp_count = 0

    for conn, pid in raw_conns:
        proto = (
            "TCP" if conn.type == socket.SOCK_STREAM
            else "UDP" if conn.type == socket.SOCK_DGRAM
            else str(conn.type)
        )
        entry = {
            "protocol": proto,
            "local": _format_addr(conn.laddr),
            "remote": _format_addr(conn.raddr),
            "status": conn.status,
            "pid": pid,
            "process": proc_names.get(pid, "N/D") if pid is not None else "N/D",
        }

        if proto == "UDP":
            udp_count += 1
        elif conn.status == psutil.CONN_LISTEN:
            listening.append(entry)
        elif conn.status == psutil.CONN_ESTABLISHED:
            established.append(entry)

    listening.sort(key=lambda c: int(c["local"].rsplit(":", 1)[1]) if ":" in c["local"] else 0)

    return {
        "total_inet": len(raw_conns),
        "listening_count": len(listening),
        "established_count": len(established),
        "udp_count": udp_count,
        "limited_permissions": fallback_used,
        "listening": listening[:limit],
        "established": established[:limit],
    }


def collect_all() -> dict:
    return {
        "collected_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "traffic_totals": collect_traffic_totals(),
        "interfaces": collect_interfaces(),
        "connections": collect_connections(),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(collect_all(), indent=2, ensure_ascii=False))