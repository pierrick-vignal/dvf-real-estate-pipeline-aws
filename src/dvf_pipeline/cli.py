from __future__ import annotations

import argparse
from pathlib import Path

from .bronze import csv_to_bronze
from .dashboard import build_dashboard
from .download import download
from .export import export_gold


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="dvf")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("download", help="download a department-year CSV from data.gouv.fr")
    d.add_argument("--year", type=int, required=True)
    d.add_argument("--department", required=True, help="e.g. 34, 2A, 971")
    d.add_argument("--dest", type=Path, default=Path("data/raw"))

    b = sub.add_parser("bronze", help="convert a raw CSV(.gz) to partitioned Parquet")
    b.add_argument("--input", type=Path, required=True)
    b.add_argument("--out", type=Path, default=Path("data/bronze"))
    b.add_argument("--year", type=int, required=True)
    b.add_argument("--department", required=True)

    h = sub.add_parser("dashboard", help="build the static dashboard from the gold tables")
    h.add_argument("--db", type=Path, default=Path("data/dvf.duckdb"))
    h.add_argument("--out", type=Path, default=Path("docs/dashboard/index.html"))
    h.add_argument("--synthetic", action="store_true", help="label the page as synthetic data")

    e = sub.add_parser("export-gold", help="export the gold tables to Parquet for Power BI")
    e.add_argument("--db", type=Path, default=Path("data/dvf.duckdb"))
    e.add_argument("--out", type=Path, default=Path("data/powerbi"))

    args = p.parse_args(argv)
    if args.cmd == "download":
        print(download(args.year, args.department, args.dest))
    elif args.cmd == "bronze":
        print(csv_to_bronze(args.input, args.out, args.year, args.department))
    elif args.cmd == "export-gold":
        print(*export_gold(args.db, args.out), sep="\n")
    else:
        print(build_dashboard(args.db, args.out, args.synthetic))


if __name__ == "__main__":
    main()
