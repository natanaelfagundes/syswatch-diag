import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import webbrowser

from analyzers.alerts import analyze_report
from collectors.network import collect_all as collect_network
from collectors.ping_check import collect_ping_checks
from collectors.processes import collect_processes
from collectors.system import collect_all as collect_system
from exporters.html_report import export_html_report


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = get_app_dir()
OUTPUT_DIR = BASE_DIR / "output"


def build_report_data(
    top_n: int,
    interval: float,
    run_ping: bool,
    ping_count: int,
    ping_targets: list[str] | None,
) -> dict:
    system_data = collect_system()
    process_data = collect_processes(top_n=top_n, interval=interval)
    network_data = collect_network()

    ping_data = None
    if run_ping:
        print("Executando testes de ping e latência...")
        ping_data = collect_ping_checks(targets=ping_targets, count=ping_count)

    report = {
        "collected_at": system_data["collected_at"],
        "system": system_data["system"],
        "cpu": system_data["cpu"],
        "memory": system_data["memory"],
        "disks": system_data["disks"],
        "processes": process_data,
        "network": network_data,
        "ping": ping_data,
    }
    report["alerts"] = analyze_report(report)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="syswatch-diag",
        description="Coleta diagnóstico local de CPU, RAM, discos, processos, rede e ping.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Quantidade de processos exibidos no ranking (padrão: 10).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Intervalo em segundos para medição de CPU dos processos (padrão: 1.0).",
    )
    parser.add_argument(
        "--no-ping",
        action="store_true",
        help="Pula os testes de ping e latência.",
    )
    parser.add_argument(
        "--ping-count",
        type=int,
        default=4,
        help="Quantidade de pacotes ICMP por destino (padrão: 4).",
    )
    parser.add_argument(
        "--ping-targets",
        nargs="+",
        default=None,
        help="Lista de IPs/hosts personalizados para ping (ex.: 192.168.1.1 8.8.8.8).",
    )
    parser.add_argument(
        "--no-json",
        action="store_true",
        help="Não salva o arquivo .json bruto em output/.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Abre o relatório HTML no navegador padrão após gerar.",
    )
    parser.add_argument(
        "--pause",
        action="store_true",
        help="Aguarda Enter antes de fechar o terminal.",
    )
    args = parser.parse_args()

    if args.top <= 0:
        parser.error("--top precisa ser maior que 0.")
    if args.interval <= 0:
        parser.error("--interval precisa ser maior que 0.")
    if args.ping_count <= 0:
        parser.error("--ping-count precisa ser maior que 0.")
    return args


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    is_double_click_exe = getattr(sys, "frozen", False) and len(sys.argv) == 1

    print("Coletando informações do sistema, processos e rede...")
    data = build_report_data(
        top_n=args.top,
        interval=args.interval,
        run_ping=not args.no_ping,
        ping_count=args.ping_count,
        ping_targets=args.ping_targets,
    )

    alerts = data["alerts"]
    print(
        f"Status geral: {alerts['overall_label']} "
        f"({alerts['critical_count']} crítico(s), {alerts['warning_count']} aviso(s))"
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_path = OUTPUT_DIR / f"diagnostico_{timestamp}.html"
    export_html_report(data, html_path)
    print(f"Relatório HTML gerado: {html_path}")

    if not args.no_json:
        json_path = OUTPUT_DIR / f"diagnostico_{timestamp}.json"
        json_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"Dados JSON salvos: {json_path}")

    if args.open or is_double_click_exe:
        webbrowser.open(html_path.resolve().as_uri())

    if args.pause or is_double_click_exe:
        input("\nPressione Enter para fechar...")


if __name__ == "__main__":
    main()