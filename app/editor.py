"""Syntax-Check & Formatieren fuer JSON/TTL (UC 8, Editor-Tab).

Reine Pruefung: nichts wird gespeichert (kein Storage, keine DB). Fehlermeldungen sind
sanitizert - nur feste Texte plus Zeile/Spalte, nie Dateiinhalt oder Stacktrace
(CodeQL py/stack-trace-exposure, analog ParseError.public)."""

import json
from typing import Any

from rdflib import Graph

from .parsers import ParseError, detect_format, parse_document


def _err(line: int, col: int, message: str) -> dict[str, Any]:
    return {"line": line, "col": col, "message": message}


def check_content(filename: str, raw: bytes) -> dict[str, Any]:
    """Syntax-Check (JSON/TTL) + semantischer Check via parse_document.

    Rueckgabe: {format, ok, errors: [{line, col, message}], unit_count?, position_count?,
    title?, version?} - ok=True nur wenn Syntax UND Modell stimmen."""
    if not raw.strip():
        return {"format": "", "ok": False, "errors": [_err(0, 0, "Datei ist leer")]}
    fmt = detect_format(filename, raw)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"format": fmt, "ok": False, "errors": [_err(0, 0, "Datei ist kein UTF-8-Text")]}
    errors: list[dict[str, Any]] = []
    if fmt == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            errors.append(_err(exc.lineno, exc.colno, "Ungueltiges JSON"))
    else:
        try:
            Graph().parse(data=text, format="turtle")
        except Exception as exc:  # noqa: BLE001 - rdflib wirft diverse Parser-Exceptions; nur Typname + Zeile, nie Text
            line = getattr(exc, "lineno", 0) or 0
            errors.append(_err(line, 0, f"Ungueltiges Turtle (Parser: {type(exc).__name__})"))
    if errors:
        return {"format": fmt, "ok": False, "errors": errors}
    try:
        doc = parse_document(filename, raw)
    except ParseError as exc:
        return {"format": fmt, "ok": False, "errors": [_err(0, 0, exc.public)]}
    except ValueError:
        return {"format": fmt, "ok": False, "errors": [_err(0, 0, "Parse-Fehler (Details im Server-Log)")]}
    return {
        "format": fmt,
        "ok": True,
        "errors": [],
        "unit_count": doc.unit_count,
        "position_count": doc.position_count,
        "title": doc.title,
        "version": doc.version,
        "warnings": [*doc.matrix_issues, *doc.gvpl_issues, *doc.level_issues],  # D-75/D-84/D-118: korrigiert
    }


def format_content(filename: str, raw: bytes) -> dict[str, Any]:
    """Sauber formatieren: JSON mit Einrueckung 2 (UTF-8, nicht-escaped), TTL kanonisch per
    rdflib (Prefixe geordnet; Achtung: Kommentare im TTL gehen dabei verloren).
    Bei Syntaxfehler ok=False mit errors, content leer."""
    check = check_content(filename, raw)
    if not check["ok"]:
        return {**check, "content": ""}
    text = raw.decode("utf-8-sig")
    if check["format"] == "json":
        content = json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n"
    else:
        g = Graph()
        g.parse(data=text, format="turtle")
        content = g.serialize(format="turtle")
        if isinstance(content, bytes):
            content = content.decode("utf-8")
    return {"format": check["format"], "ok": True, "errors": [], "content": content}
