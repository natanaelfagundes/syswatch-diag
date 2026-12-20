import html
from pathlib import Path


CSS = """
:root {
  --bg: #0f1117;
  --card: #161b22;
  --border: #262c36;
  --text: #e6edf3;
  --muted: #8b949e;
  --accent: #38bdf8;
  --ok: #22c55e;
  --warn: #f59e0b;
  --danger: #ef4444;
  --bar-bg: #21262d;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  padding: 24px;
}
.container { max-width: 1120px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }
header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  border-bottom: 1px solid var(--border);
  padding-bottom: 14px;
}
header h1 { font-size: 1.5rem; letter-spacing: -0.02em; }
header .meta { color: var(--muted); font-size: 0.9rem; }
.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
h2 { font-size: 1.05rem; margin-bottom: 12px; color: var(--text); }
.section-head h2 { margin-bottom: 0; }
.grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; }
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 18px;
}
.kpi-label { color: var(--muted); font-size: 0.85rem; margin-bottom: 4px; }
.kpi-value { font-size: 1.75rem; font-weight: 700; margin-bottom: 8px; }
.kpi-sub { color: var(--muted); font-size: 0.82rem; margin-top: 8px; }
.bar { background: var(--bar-bg); border-radius: 999px; height: 8px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 999px; }
.cores { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 10px; margin-top: 12px; }
.core-item { background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 8px; font-size: 0.8rem; }
.info-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; font-size: 0.9rem; }
.info-item span { display: block; color: var(--muted); font-size: 0.78rem; }
.alerts-list { display: flex; flex-direction: column; gap: 10px; }
.alert-item {
  background: var(--bg);
  border: 1px solid var(--border);
  border-left: 4px solid var(--ok);
  border-radius: 8px;
  padding: 12px 14px;
}
.alert-critical { border-left-color: var(--danger); }
.alert-warning { border-left-color: var(--warn); }
.alert-ok { border-left-color: var(--ok); }
.alert-top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 4px; }
.alert-title { font-weight: 600; font-size: 0.94rem; }
.alert-detail { color: var(--muted); font-size: 0.84rem; }
.alert-rec { color: var(--text); font-size: 0.83rem; margin-top: 4px; opacity: 0.9; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }
th { color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.03em; }
tr:last-child td { border-bottom: none; }
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
}
.badge-up, .badge-ok { background: rgba(34, 197, 94, 0.15); color: var(--ok); }
.badge-warn { background: rgba(245, 158, 11, 0.15); color: var(--warn); }
.badge-down, .badge-crit { background: rgba(239, 68, 68, 0.15); color: var(--danger); }
.note { color: var(--muted); font-size: 0.82rem; margin-bottom: 10px; }
footer { color: var(--muted); font-size: 0.8rem; text-align: center; padding-top: 8px; }
"""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def status_color(percent: float) -> str:
    if percent >= 85:
        return "#ef4444"
    if percent >= 70:
        return "#f59e0b"
    return "#22c55e"


def render_bar(percent: float) -> str:
    clamped = max(0.0, min(100.0, float(percent)))
    color = status_color(clamped)
    return (
        f'<div class="bar">'
        f'<div class="bar-fill" style="width: {clamped:.1f}%; background: {color};"></div>'
        f'</div>'
    )


def _fmt_ms(value: float | None) -> str:
    return f"{value:.1f} ms" if value is not None else "—"


def _severity_badge(severity: str) -> tuple[str, str]:
    if severity == "critical":
        return "badge-crit", "CRÍTICO"
    if severity == "warning":
        return "badge-warn", "ATENÇÃO"
    return "badge-ok", "OK"


def _render_alerts_section(alerts: dict | None) -> str:
    if not alerts:
        return ""

    overall_cls, _ = _severity_badge(alerts.get("overall_status", "ok"))
    crit = alerts.get("critical_count", 0)
    warn = alerts.get("warning_count", 0)
    summary_text = f"{alerts.get('overall_label', 'OK')} · {crit} crítico(s), {warn} aviso(s)"

    items_html = []
    for item in alerts.get("items", []):
        sev = item.get("severity", "ok")
        badge_cls, badge_txt = _severity_badge(sev)
        items_html.append(
            f'<div class="alert-item alert-{esc(sev)}">'
            f'<div class="alert-top">'
            f'<span class="badge {badge_cls}">{badge_txt}</span>'
            f'<span class="badge" style="background: #21262d; color: #8b949e;">{esc(item.get("category", "Geral"))}</span>'
            f'<span class="alert-title">{esc(item.get("title", ""))}</span>'
            f'</div>'
            f'<div class="alert-detail">{esc(item.get("detail", ""))}</div>'
            f'<div class="alert-rec">Ação sugerida: {esc(item.get("recommendation", ""))}</div>'
            f'</div>'
        )

    return f"""
    <section class="card">
      <div class="section-head">
        <h2>Alertas e Diagnóstico Automático</h2>
        <span class="badge {overall_cls}">{esc(summary_text)}</span>
      </div>
      <div class="alerts-list">{"".join(items_html)}</div>
    </section>
    """


def _render_ping_section(ping: dict | None) -> str:
    if not ping:
        return """
    <section class="card">
      <h2>Latência e Perda de Pacotes (Ping)</h2>
      <p class="note">Teste de ping desabilitado nesta execução (--no-ping).</p>
    </section>
    """

    targets = ping.get("targets", [])
    gw = ping.get("gateway_detected")
    meta = f"Pacotes por destino: {ping.get('count_per_target', 4)}"
    if gw:
        meta += f" · Gateway detectado: {gw}"

    if not targets:
        body = '<tr><td colspan="7">Nenhum destino de ping configurado.</td></tr>'
    else:
        rows = []
        for t in targets:
            loss = float(t.get("loss_percent", 100.0))
            if not t.get("reachable") or loss >= 5.0:
                badge_cls, badge_txt = "badge-down", "FALHA / PERDA"
            elif loss > 0.0:
                badge_cls, badge_txt = "badge-warn", "INSTÁVEL"
            else:
                badge_cls, badge_txt = "badge-up", "OK"

            rows.append(
                "<tr>"
                f"<td>{esc(t.get('label', ''))}</td>"
                f"<td>{esc(t.get('target', ''))}</td>"
                f'<td><span class="badge {badge_cls}">{badge_txt}</span></td>'
                f"<td>{esc(t.get('received', 0))}/{esc(t.get('sent', 0))}</td>"
                f"<td>{loss:.1f}%</td>"
                f"<td>{_fmt_ms(t.get('min_ms'))} / {_fmt_ms(t.get('avg_ms'))} / {_fmt_ms(t.get('max_ms'))}</td>"
                f"<td>{_fmt_ms(t.get('jitter_ms'))}</td>"
                "</tr>"
            )
        body = "\n".join(rows)

    return f"""
    <section class="card">
      <h2>Latência e Perda de Pacotes (Ping)</h2>
      <p class="note">{esc(meta)}</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Origem / Escopo</th>
              <th>Destino</th>
              <th>Status</th>
              <th>Recebidos</th>
              <th>Perda</th>
              <th>Mín / Méd / Máx</th>
              <th>Jitter</th>
            </tr>
          </thead>
          <tbody>{body}</tbody>
        </table>
      </div>
    </section>
    """


def _render_process_rows(items: list[dict]) -> str:
    if not items:
        return '<tr><td colspan="5">Nenhum processo encontrado.</td></tr>'
    rows = []
    for p in items:
        rows.append(
            "<tr>"
            f"<td>{esc(p['pid'])}</td>"
            f"<td>{esc(p['name'])}</td>"
            f"<td>{p['cpu_percent']:.1f}%</td>"
            f"<td>{p['memory_rss_mb']:.2f} MB</td>"
            f"<td>{p['memory_percent']:.2f}%</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _render_connection_rows(items: list[dict]) -> str:
    if not items:
        return '<tr><td colspan="5">Nenhuma conexão registrada.</td></tr>'
    rows = []
    for c in items:
        rows.append(
            "<tr>"
            f"<td>{esc(c['protocol'])}</td>"
            f"<td>{esc(c['local'] or '-')}</td>"
            f"<td>{esc(c['remote'] or '-')}</td>"
            f"<td>{esc(c['pid'] if c['pid'] is not None else 'N/D')}</td>"
            f"<td>{esc(c['process'])}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def render_html(data: dict) -> str:
    collected_at = data["collected_at"]
    sys_info = data["system"]
    cpu = data["cpu"]
    mem = data["memory"]
    disks = data["disks"]
    procs = data["processes"]
    net = data["network"]

    freq_text = f"{cpu['freq_mhz']} MHz" if cpu.get("freq_mhz") is not None else "N/D"
    phys_cores = cpu["physical_cores"] if cpu.get("physical_cores") is not None else "N/D"
    log_cores = cpu["logical_cores"] if cpu.get("logical_cores") is not None else "N/D"

    core_blocks = "\n".join(
        f'<div class="core-item">Núcleo {idx}: <strong>{val:.1f}%</strong>{render_bar(val)}</div>'
        for idx, val in enumerate(cpu.get("per_core_percent", []))
    )

    if disks:
        disk_rows = "\n".join(
            "<tr>"
            f"<td>{esc(d['device'])}</td>"
            f"<td>{esc(d['mountpoint'])}</td>"
            f"<td>{esc(d['fstype'] or 'N/D')}</td>"
            f"<td>{d['used_gb']:.2f} / {d['total_gb']:.2f} GB</td>"
            f"<td>{d['free_gb']:.2f} GB</td>"
            f"<td style='min-width: 120px;'>{d['percent']:.1f}%{render_bar(d['percent'])}</td>"
            "</tr>"
            for d in disks
        )
    else:
        disk_rows = '<tr><td colspan="6">Nenhuma partição acessível encontrada.</td></tr>'

    traffic = net.get("traffic_totals")
    if traffic:
        traffic_summary = (
            f"Enviado: {traffic['sent_mb']:.2f} MB ({traffic['packets_sent']} pcts) · "
            f"Recebido: {traffic['recv_mb']:.2f} MB ({traffic['packets_recv']} pcts) · "
            f"Erros (in/out): {traffic['errin']}/{traffic['errout']} · "
            f"Descartes (in/out): {traffic['dropin']}/{traffic['dropout']}"
        )
    else:
        traffic_summary = "Contadores de tráfego indisponíveis."

    if_rows = []
    for iface in net.get("interfaces", []):
        badge_cls = "badge-up" if iface["is_up"] else "badge-down"
        badge_txt = "UP" if iface["is_up"] else "DOWN"
        speed_txt = f"{iface['speed_mbps']} Mbps" if iface["speed_mbps"] else "N/D"
        addr_lines = "<br>".join(
            f"{esc(a['type'])}: {esc(a['address'])}" for a in iface.get("addresses", [])
        ) or "—"
        if iface.get("io"):
            io_txt = f"↑ {iface['io']['sent_mb']:.2f} MB / ↓ {iface['io']['recv_mb']:.2f} MB"
        else:
            io_txt = "N/D"
        if_rows.append(
            "<tr>"
            f"<td>{esc(iface['name'])}</td>"
            f'<td><span class="badge {badge_cls}">{badge_txt}</span></td>'
            f"<td>{esc(speed_txt)}</td>"
            f"<td>{esc(iface['mtu'])}</td>"
            f"<td>{addr_lines}</td>"
            f"<td>{esc(io_txt)}</td>"
            "</tr>"
        )
    interfaces_html = "\n".join(if_rows) or '<tr><td colspan="6">Nenhuma interface encontrada.</td></tr>'

    conns = net.get("connections", {})
    perm_note = (
        '<p class="note">Aviso: leitura limitada de conexões (sem privilégios elevados).</p>'
        if conns.get("limited_permissions")
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>syswatch-diag · {esc(sys_info['hostname'])}</title>
  <style>{CSS}</style>
</head>
<body>
  <div class="container">
    <header>
      <h1>syswatch-diag</h1>
      <div class="meta">Host: <strong>{esc(sys_info['hostname'])}</strong> · Coletado em {esc(collected_at)}</div>
    </header>

    <section class="grid-3">
      <div class="card">
        <div class="kpi-label">Uso de CPU</div>
        <div class="kpi-value">{cpu['usage_percent']:.1f}%</div>
        {render_bar(cpu['usage_percent'])}
        <div class="kpi-sub">{esc(phys_cores)} físicos / {esc(log_cores)} lógicos · {esc(freq_text)}</div>
      </div>
      <div class="card">
        <div class="kpi-label">Memória RAM</div>
        <div class="kpi-value">{mem['percent']:.1f}%</div>
        {render_bar(mem['percent'])}
        <div class="kpi-sub">{mem['used_gb']:.2f} GB em uso de {mem['total_gb']:.2f} GB ({mem['available_gb']:.2f} GB livres)</div>
      </div>
      <div class="card">
        <div class="kpi-label">Processos e Conexões</div>
        <div class="kpi-value">{esc(procs['total_processes'])}</div>
        <div class="kpi-sub">
          Portas em escuta: {esc(conns.get('listening_count', 0))} ·
          TCP ativas: {esc(conns.get('established_count', 0))} ·
          UDP: {esc(conns.get('udp_count', 0))}
        </div>
      </div>
    </section>

    {_render_alerts_section(data.get("alerts"))}

    <section class="card">
      <h2>Sistema</h2>
      <div class="info-grid">
        <div class="info-item"><span>Sistema Operacional</span>{esc(sys_info['os'])}</div>
        <div class="info-item"><span>Versão / Build</span>{esc(sys_info['os_version'])}</div>
        <div class="info-item"><span>Arquitetura</span>{esc(sys_info['architecture'])}</div>
        <div class="info-item"><span>Processador</span>{esc(sys_info['processor'])}</div>
        <div class="info-item"><span>Ligado desde</span>{esc(sys_info['boot_time'])}</div>
        <div class="info-item"><span>Tempo ligado (Uptime)</span>{esc(sys_info['uptime'])}</div>
      </div>
      <div class="cores">{core_blocks}</div>
    </section>

    <section class="card">
      <h2>Discos e Partições</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Dispositivo</th>
              <th>Ponto de Montagem</th>
              <th>Sistema</th>
              <th>Usado / Total</th>
              <th>Livre</th>
              <th>Uso</th>
            </tr>
          </thead>
          <tbody>{disk_rows}</tbody>
        </table>
      </div>
    </section>

    <section class="grid-2">
      <div class="card">
        <h2>Top Processos por Memória (RSS)</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>PID</th><th>Nome</th><th>CPU</th><th>RAM</th><th>% RAM</th></tr>
            </thead>
            <tbody>{_render_process_rows(procs.get('top_by_memory', []))}</tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <h2>Top Processos por CPU</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>PID</th><th>Nome</th><th>CPU</th><th>RAM</th><th>% RAM</th></tr>
            </thead>
            <tbody>{_render_process_rows(procs.get('top_by_cpu', []))}</tbody>
          </table>
        </div>
      </div>
    </section>

    {_render_ping_section(data.get("ping"))}

    <section class="card">
      <h2>Interfaces de Rede</h2>
      <p class="note">{esc(traffic_summary)}</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Interface</th><th>Status</th><th>Velocidade</th><th>MTU</th><th>Endereços</th><th>Tráfego</th></tr>
          </thead>
          <tbody>{interfaces_html}</tbody>
        </table>
      </div>
    </section>

    <section class="grid-2">
      <div class="card">
        <h2>Portas em Escuta (LISTEN)</h2>
        {perm_note}
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Proto</th><th>Local</th><th>Remoto</th><th>PID</th><th>Processo</th></tr>
            </thead>
            <tbody>{_render_connection_rows(conns.get('listening', []))}</tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <h2>Conexões TCP Ativas (ESTABLISHED)</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Proto</th><th>Local</th><th>Remoto</th><th>PID</th><th>Processo</th></tr>
            </thead>
            <tbody>{_render_connection_rows(conns.get('established', []))}</tbody>
          </table>
        </div>
      </div>
    </section>

    <footer>Relatório gerado localmente por syswatch-diag.</footer>
  </div>
</body>
</html>
"""


def export_html_report(data: dict, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_html(data), encoding="utf-8")
    return output_path