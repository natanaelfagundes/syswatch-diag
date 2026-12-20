import argparse
from datetime import datetime
import json
from pathlib import Path
import webbrowser

from collectors.network import collect_all as collect_network
from collectors.processes import collect_processes
from collectors.system import collect_all as collect_system
from exporters.html_report import export_html_report


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"


def build_report_data(top_n: int, interval: float) -> dict:
    system_data = collect_system()
    process_data = collect_processes(top_n=top_n, interval=interval)
    network_data = collect_network()

    return {
        "collected_at": system_data["collected_at"],
        "system": system_data["system"],
        "cpu": system_data["cpu"],
        "memory": system_data["memory"],
        "disks": system_data["disks"],
        "processes": process_data,
        "network": network_data,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="syswatch-diag",
        description="Coleta diagnóstico local de CPU, RAM, discos, processos e rede.",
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
        "--no-json",
        action="store_true",
        help="Não salva o arquivo .json bruto em output/.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Abre o relatório HTML no navegador padrão após gerar.",
    )
    args = parser.parse_args()

    if args.top <= 0:
        parser.error("--top precisa ser maior que 0.")
    if args.interval <= 0:
        parser.error("--interval precisa ser maior que 0.")
    return args


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Coletando informações do sistema, processos e rede...")
    data = build_report_data(top_n=args.top, interval=args.interval)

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

    if args.open:
        webbrowser.open(html_path.resolve().as_uri())


if __name__ == "__main__":
    main()