THRESHOLDS = {
    "cpu_warn": 75.0,
    "cpu_crit": 90.0,
    "ram_warn": 80.0,
    "ram_crit": 90.0,
    "disk_warn": 80.0,
    "disk_crit": 90.0,
    "disk_free_warn_gb": 15.0,
    "disk_free_crit_gb": 5.0,
    "proc_cpu_warn": 50.0,
    "proc_ram_pct_warn": 25.0,
    "gateway_warn_ms": 15.0,
    "gateway_crit_ms": 50.0,
    "ping_warn_ms": 60.0,
    "ping_crit_ms": 120.0,
    "ping_loss_warn": 0.0,   # > 0%
    "ping_loss_crit": 5.0,   # >= 5%
}

SEVERITY_ORDER = {"critical": 0, "warning": 1, "ok": 2}


def _add_alert(
    alerts: list[dict],
    severity: str,
    category: str,
    title: str,
    detail: str,
    recommendation: str,
) -> None:
    alerts.append({
        "severity": severity,
        "category": category,
        "title": title,
        "detail": detail,
        "recommendation": recommendation,
    })


def analyze_report(data: dict) -> dict:
    alerts: list[dict] = []

    # --- CPU ---
    cpu = data.get("cpu", {})
    cpu_pct = float(cpu.get("usage_percent", 0.0))
    if cpu_pct >= THRESHOLDS["cpu_crit"]:
        _add_alert(
            alerts, "critical", "CPU",
            f"Uso crítico de CPU ({cpu_pct:.1f}%)",
            "O processador está próximo da saturação no momento da coleta.",
            "Verifique os processos no topo do ranking de CPU e avalie encerrar tarefas travadas ou desnecessárias.",
        )
    elif cpu_pct >= THRESHOLDS["cpu_warn"]:
        _add_alert(
            alerts, "warning", "CPU",
            f"Uso elevado de CPU ({cpu_pct:.1f}%)",
            "O processador está sob carga alta.",
            "Acompanhe o consumo ao longo do tempo e confira quais processos estão puxando mais ciclos.",
        )

    # --- Memória RAM ---
    mem = data.get("memory", {})
    mem_pct = float(mem.get("percent", 0.0))
    mem_avail = float(mem.get("available_gb", 0.0))
    if mem_pct >= THRESHOLDS["ram_crit"]:
        _add_alert(
            alerts, "critical", "RAM",
            f"Memória RAM crítica ({mem_pct:.1f}%)",
            f"Restam apenas {mem_avail:.2f} GB livres de {mem.get('total_gb', 0):.2f} GB.",
            "Feche abas/aplicativos pesados no ranking de RAM; falta de memória força paginação em disco e deixa o PC lento.",
        )
    elif mem_pct >= THRESHOLDS["ram_warn"]:
        _add_alert(
            alerts, "warning", "RAM",
            f"Memória RAM elevada ({mem_pct:.1f}%)",
            f"Apenas {mem_avail:.2f} GB disponíveis no momento.",
            "Inspecione os processos que mais consomem RAM (RSS) para evitar gargalos de memória.",
        )

    # --- Discos / Partições ---
    for disk in data.get("disks", []):
        pct = float(disk.get("percent", 0.0))
        free_gb = float(disk.get("free_gb", 0.0))
        mount = disk.get("mountpoint") or disk.get("device") or "Disco"
        if pct >= THRESHOLDS["disk_crit"] or free_gb <= THRESHOLDS["disk_free_crit_gb"]:
            _add_alert(
                alerts, "critical", "Disco",
                f"Espaço crítico em {mount} ({pct:.1f}% usado)",
                f"Restam apenas {free_gb:.2f} GB livres nessa partição.",
                "Limpe arquivos temporários, lixeira, cache de navegador ou mova arquivos grandes para liberar espaço.",
            )
        elif pct >= THRESHOLDS["disk_warn"] or free_gb <= THRESHOLDS["disk_free_warn_gb"]:
            _add_alert(
                alerts, "warning", "Disco",
                f"Pouco espaço livre em {mount} ({pct:.1f}% usado)",
                f"Restam {free_gb:.2f} GB livres nessa partição.",
                "Planeje uma limpeza preventiva para manter margem de desempenho e atualizações do sistema.",
            )

    # --- Processos ---
    procs = data.get("processes", {})
    top_cpu = procs.get("top_by_cpu", [])
    if top_cpu and float(top_cpu[0].get("cpu_percent", 0.0)) >= THRESHOLDS["proc_cpu_warn"]:
        p = top_cpu[0]
        _add_alert(
            alerts, "warning", "Processos",
            f"Processo concentrando CPU: {p['name']} (PID {p['pid']})",
            f"Sozinho, está consumindo {p['cpu_percent']:.1f}% da CPU total.",
            "Confirme se é uma tarefa legítima (atualização, antivírus, renderização) ou processo travado.",
        )

    top_mem = procs.get("top_by_memory", [])
    if top_mem and float(top_mem[0].get("memory_percent", 0.0)) >= THRESHOLDS["proc_ram_pct_warn"]:
        p = top_mem[0]
        _add_alert(
            alerts, "warning", "Processos",
            f"Alto uso de RAM por {p['name']} (PID {p['pid']})",
            f"Aloca {p['memory_rss_mb']:.1f} MB ({p['memory_percent']:.2f}% da RAM física).",
            "Verifique vazamento de memória ou excesso de abas/instâncias abertas desse programa.",
        )

    # --- Erros/Descartes de Rede ---
    net = data.get("network", {})
    traffic = net.get("traffic_totals") or {}
    errors = int(traffic.get("errin", 0)) + int(traffic.get("errout", 0))
    drops = int(traffic.get("dropin", 0)) + int(traffic.get("dropout", 0))
    if errors > 0 or drops > 0:
        _add_alert(
            alerts, "warning", "Rede",
            "Erros ou descartes acumulados nas interfaces de rede",
            f"Erros (in/out): {traffic.get('errin', 0)}/{traffic.get('errout', 0)} · Descartes (in/out): {traffic.get('dropin', 0)}/{traffic.get('dropout', 0)}.",
            "Verifique cabo, porta do switch/roteador, interferência de Wi-Fi ou driver da placa de rede.",
        )

    # --- Ping / Latência (com correlação gateway vs externo) ---
    ping = data.get("ping")
    if ping and ping.get("targets"):
        targets = ping["targets"]
        gw_results = [t for t in targets if t.get("is_gateway")]
        gw_healthy = bool(gw_results) and all(
            t["reachable"]
            and t["loss_percent"] == 0
            and (t["avg_ms"] is not None and t["avg_ms"] < THRESHOLDS["gateway_warn_ms"])
            for t in gw_results
        )

        for t in targets:
            label = t["label"]
            host = t["target"]
            loss = float(t.get("loss_percent", 100.0))
            avg_ms = t.get("avg_ms")
            is_gw = bool(t.get("is_gateway"))

            if not t.get("reachable"):
                if is_gw:
                    rec = "Falha na rede interna: revise cabo de rede, sinal Wi-Fi, adaptador ou roteador local."
                elif gw_healthy:
                    rec = "O gateway respondeu bem — provável problema no link externo, operadora, DNS ou bloqueio de ICMP."
                else:
                    rec = "Confirme se há conexão ativa com a rede local e com a internet (ou se o destino bloqueia ping)."
                _add_alert(
                    alerts, "critical", "Ping",
                    f"Sem resposta de {label} ({host})",
                    t.get("error") or f"Perda total de pacotes ({loss:.1f}%).",
                    rec,
                )
                continue

            if loss >= THRESHOLDS["ping_loss_crit"]:
                rec = (
                    "Verifique cabo/conector, interferência de Wi-Fi ou saturação na rede interna."
                    if is_gw
                    else (
                        "Gateway está estável — indício de perda de pacotes no link externo/operadora."
                        if gw_healthy
                        else "Teste também por cabo de rede para isolar se a perda é no Wi-Fi ou no provedor."
                    )
                )
                _add_alert(
                    alerts, "critical", "Ping",
                    f"Perda alta de pacotes em {host} ({loss:.1f}%)",
                    f"Recebidos {t['received']} de {t['sent']} pacotes ({label}).",
                    rec,
                )
            elif loss > THRESHOLDS["ping_loss_warn"]:
                _add_alert(
                    alerts, "warning", "Ping",
                    f"Perda intermitente de pacotes em {host} ({loss:.1f}%)",
                    f"Recebidos {t['received']} de {t['sent']} pacotes ({label}).",
                    "Repita o teste com --ping-count 20 e compare Wi-Fi vs cabo para confirmar estabilidade.",
                )

            warn_ms = THRESHOLDS["gateway_warn_ms"] if is_gw else THRESHOLDS["ping_warn_ms"]
            crit_ms = THRESHOLDS["gateway_crit_ms"] if is_gw else THRESHOLDS["ping_crit_ms"]
            if avg_ms is not None:
                if avg_ms >= crit_ms:
                    _add_alert(
                        alerts, "critical", "Ping",
                        f"Latência crítica para {host} ({avg_ms:.1f} ms)",
                        f"Mín {t['min_ms']:.1f} ms · Máx {t['max_ms']:.1f} ms · Jitter {t['jitter_ms']:.1f} ms.",
                        "Atraso alto na rede interna (gateway)." if is_gw else (
                            "Gateway respondeu rápido — provável gargalo de rota ou operadora."
                            if gw_healthy else "Verifique downloads/uploads em paralelo e qualidade do sinal Wi-Fi."
                        ),
                    )
                elif avg_ms >= warn_ms:
                    _add_alert(
                        alerts, "warning", "Ping",
                        f"Latência elevada para {host} ({avg_ms:.1f} ms)",
                        f"Mín {t['min_ms']:.1f} ms · Máx {t['max_ms']:.1f} ms · Jitter {t['jitter_ms']:.1f} ms.",
                        "Fique atento a instabilidade em chamadas de vídeo, sistemas em nuvem ou PDV remoto.",
                    )

    alerts.sort(key=lambda item: SEVERITY_ORDER.get(item["severity"], 9))
    critical_count = sum(1 for a in alerts if a["severity"] == "critical")
    warning_count = sum(1 for a in alerts if a["severity"] == "warning")

    if critical_count > 0:
        overall_status = "critical"
        overall_label = "Atenção Crítica"
    elif warning_count > 0:
        overall_status = "warning"
        overall_label = "Pontos de Atenção"
    else:
        overall_status = "ok"
        overall_label = "Saudável"
        _add_alert(
            alerts, "ok", "Sistema",
            "Nenhum gargalo detectado nas métricas coletadas",
            "CPU, RAM, espaço em disco, rede e latência estão dentro dos limites configurados.",
            "Continue monitorando periodicamente ou ajuste os limites em analyzers/alerts.py se precisar de alertas mais rígidos.",
        )

    return {
        "overall_status": overall_status,
        "overall_label": overall_label,
        "critical_count": critical_count,
        "warning_count": warning_count,
        "items": alerts,
    }