from datetime import datetime
import ipaddress
import platform
import re
import subprocess


def _decode_output(raw: bytes) -> str:
    encoding = "oem" if platform.system().lower() == "windows" else "utf-8"
    return raw.decode(encoding, errors="replace")


def _is_valid_ipv4(candidate: str) -> bool:
    try:
        addr = ipaddress.IPv4Address(candidate)
        return str(addr) != "0.0.0.0"
    except ipaddress.AddressValueError:
        return False


def detect_default_gateway() -> str | None:
    if platform.system().lower() != "windows":
        return None

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            ["ipconfig"],
            capture_output=True,
            timeout=5,
            creationflags=creationflags,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None

    lines = _decode_output(proc.stdout).splitlines()
    for idx, line in enumerate(lines):
        # Evita falhar por acentuação (CP850/UTF-8) em "Gateway Padrão"
        if re.search(r"(?:Gateway\s+Padr\S*|Default\s+Gateway)", line, re.IGNORECASE):
            match = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", line)
            if match and _is_valid_ipv4(match.group(1)):
                return match.group(1)
            # Em dual-stack, o IPv4 pode vir na linha seguinte após o IPv6
            if idx + 1 < len(lines):
                next_match = re.match(r"^\s+(\d{1,3}(?:\.\d{1,3}){3})\s*$", lines[idx + 1])
                if next_match and _is_valid_ipv4(next_match.group(1)):
                    return next_match.group(1)
    return None


def ping_host(
    target: str,
    label: str,
    is_gateway: bool = False,
    count: int = 4,
    timeout_ms: int = 1000,
) -> dict:
    if not target or target.startswith("-"):
        return {
            "label": label,
            "target": target,
            "is_gateway": is_gateway,
            "reachable": False,
            "sent": count,
            "received": 0,
            "loss_percent": 100.0,
            "min_ms": None,
            "avg_ms": None,
            "max_ms": None,
            "jitter_ms": None,
            "error": "Alvo inválido.",
        }

    is_windows = platform.system().lower() == "windows"
    if is_windows:
        cmd = ["ping", "-n", str(count), "-w", str(timeout_ms), target]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        timeout_sec = max(1, round(timeout_ms / 1000))
        cmd = ["ping", "-c", str(count), "-W", str(timeout_sec), target]
        creationflags = 0

    proc_timeout = max(10, count * (timeout_ms / 1000 + 1) + 3)

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=proc_timeout,
            creationflags=creationflags,
        )
        output = _decode_output(proc.stdout) + "\n" + _decode_output(proc.stderr)
    except subprocess.TimeoutExpired:
        return {
            "label": label,
            "target": target,
            "is_gateway": is_gateway,
            "reachable": False,
            "sent": count,
            "received": 0,
            "loss_percent": 100.0,
            "min_ms": None,
            "avg_ms": None,
            "max_ms": None,
            "jitter_ms": None,
            "error": "Tempo limite excedido ao executar o ping.",
        }
    except (FileNotFoundError, OSError) as exc:
        return {
            "label": label,
            "target": target,
            "is_gateway": is_gateway,
            "reachable": False,
            "sent": count,
            "received": 0,
            "loss_percent": 100.0,
            "min_ms": None,
            "avg_ms": None,
            "max_ms": None,
            "jitter_ms": None,
            "error": str(exc),
        }

    # Extrai cada resposta individual (suporta tempo=14ms, tempo<1ms, tempo=<1ms, time=12.4 ms)
    raw_matches = re.findall(
        r"(?:tempo|time)\s*([=<])\s*(<?)\s*(\d+(?:[.,]\d+)?)\s*ms",
        output,
        re.IGNORECASE,
    )
    rtts = []
    for op, lt_sign, num_str in raw_matches:
        val = float(num_str.replace(",", "."))
        if (op == "<" or lt_sign == "<") and val <= 1.0:
            rtts.append(0.5)
        else:
            rtts.append(val)

    received = len(rtts)
    loss_match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*%\s*(?:de\s+)?(?:perda|packet\s+loss|loss)",
        output,
        re.IGNORECASE,
    )
    if loss_match:
        loss_pct = float(loss_match.group(1).replace(",", "."))
    else:
        loss_pct = round(max(0.0, ((count - received) / count) * 100), 1)

    if rtts:
        min_ms = round(min(rtts), 1)
        avg_ms = round(sum(rtts) / len(rtts), 1)
        max_ms = round(max(rtts), 1)
        jitter_ms = (
            round(sum(abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))) / (len(rtts) - 1), 1)
            if len(rtts) > 1
            else 0.0
        )
        reachable = True
        error = None
    else:
        min_ms = avg_ms = max_ms = jitter_ms = None
        reachable = False
        error = "Sem resposta do host."

    return {
        "label": label,
        "target": target,
        "is_gateway": is_gateway,
        "reachable": reachable,
        "sent": count,
        "received": received,
        "loss_percent": loss_pct,
        "min_ms": min_ms,
        "avg_ms": avg_ms,
        "max_ms": max_ms,
        "jitter_ms": jitter_ms,
        "error": error,
    }


def collect_ping_checks(
    targets: list[str] | None = None,
    count: int = 4,
    timeout_ms: int = 1000,
) -> dict:
    gateway = None
    plan: list[tuple[str, str, bool]] = []

    if targets:
        for host in targets:
            cleaned = host.strip()
            if cleaned:
                plan.append(("Alvo personalizado", cleaned, False))
    else:
        gateway = detect_default_gateway()
        if gateway:
            plan.append(("Rede interna (Gateway)", gateway, True))
        plan.append(("Internet (DNS Google)", "8.8.8.8", False))
        plan.append(("Internet (DNS Cloudflare)", "1.1.1.1", False))

    seen: set[str] = set()
    results = []
    for label, host, is_gw in plan:
        if host in seen:
            continue
        seen.add(host)
        results.append(
            ping_host(
                target=host,
                label=label,
                is_gateway=is_gw,
                count=count,
                timeout_ms=timeout_ms,
            )
        )

    return {
        "collected_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "count_per_target": count,
        "gateway_detected": gateway,
        "targets": results,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(collect_ping_checks(), indent=2, ensure_ascii=False))