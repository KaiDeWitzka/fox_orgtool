"""CLI: `python -m app web` (Server), `python -m app health` (Healthcheck), `python -m app parse <datei> [--svg out.svg] [--pdf out.pdf]`,
`python -m app mandant liste|anlegen|uebernehmen|sperren|entsperren` (Betreiber, D-99)."""

import argparse
import sys
import urllib.request

from .config import get_settings
from .logsetup import get_logger

logger = get_logger("cli")


def cmd_web() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.web:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        forwarded_allow_ips=settings.forwarded_allow_ips or None,
        proxy_headers=bool(settings.forwarded_allow_ips),
    )


def cmd_health() -> int:
    settings = get_settings()
    url = f"http://127.0.0.1:{settings.port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            ok = resp.status == 200
    except OSError:
        ok = False
    if not ok:
        logger.error("healthcheck fehlgeschlagen: %s", url)
        return 1
    return 0


def cmd_parse(argv: list[str]) -> int:
    from .layout import make_layout
    from .parsers import parse_document
    from .pdf import render_pdf
    from .svg import render_svg

    p = argparse.ArgumentParser(prog="parse", description="Organigramm-Datei (JSON/TTL) konvertieren")
    p.add_argument("datei")
    p.add_argument("--svg")
    p.add_argument("--pdf")
    p.add_argument(
        "--layout", default="tree", choices=["tree", "indented", "sunburst", "radial", "treemap", "force", "matrix"]
    )
    p.add_argument(
        "--paper",
        default="",
        choices=["", "A0", "A1", "A2", "A3", "A4"],
        help="PDF-Papierformat (Default: aus dem Dokument)",
    )
    p.add_argument(
        "--orientation",
        default="",
        choices=["", "portrait", "landscape"],
        help="PDF-Ausrichtung (Default: aus dem Dokument)",
    )
    args = p.parse_args(argv)
    with open(args.datei, "rb") as fh:  # CLI, expliziter Pfad
        raw = fh.read()
    try:
        doc = parse_document(args.datei, raw)
    except ValueError as exc:
        logger.error("parse fehlgeschlagen: %s", exc)
        return 2
    print(
        f"{doc.title} | Version {doc.version or '-'} | {doc.unit_count} Einheiten | {doc.position_count} Posten | Format {doc.source_format}"
    )
    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(render_svg(doc, make_layout(doc, args.layout)))
        print(f"SVG geschrieben: {args.svg}")
    if args.pdf:
        with open(args.pdf, "wb") as fh:
            fh.write(render_pdf(doc, paper=args.paper, orientation=args.orientation, layout=args.layout))
        print(f"PDF geschrieben: {args.pdf}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "web"
    if cmd == "web":
        cmd_web()
        return 0
    if cmd == "health":
        return cmd_health()
    if cmd == "parse":
        return cmd_parse(argv[1:])
    if cmd == "mandant":
        from .mandanten import cli

        return cli(argv[1:], get_settings())
    print(f"unbekannter Befehl: {cmd} (web|health|parse|mandant)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
