"""D-82: Die deutsche Oberflaeche siezt durchgehend (wie das Benutzerhandbuch).

Geprueft werden die deutschen Texte in app/static/i18n.js sowie die Vorbelegungen in
index.html und login.html: keine Du-Pronomen und keine Aufforderungen in Du-Form am Satzanfang.
"""

import json
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"

_DU = re.compile(r"\b(du|dein\w*|dir|dich|Du|Dein\w*|Dir|Dich)\b")
# Aufforderungen in Du-Form, wie sie in Hinweisen vorkamen (Satzanfang oder nach Komma)
_DU_IMPERATIV = re.compile(
    r"(?:^|[.!?:;,]\s+|[„(]\s*)(Wähle|wähle|Lege|lege|Lade|lade|Prüfe|prüfe|Korrigiere|korrigiere|"
    r"Bestätige|bestätige|Gib|gib|Trage|trage|Klicke|klicke|Ziehe|ziehe|Hake|hake|Nutze|nutze|"
    r"Setze|setze|Speichere|speichere|Ergänze|ergänze)\b"
)


def _deutsche_texte() -> list[tuple[str, str]]:
    js = (STATIC / "i18n.js").read_text(encoding="utf-8")
    de = js[: js.index("\n  en: {")]
    out = [(m.group(1), json.loads(m.group(2))) for m in re.finditer(r'^\s+(\w+):\s*("(?:[^"\\]|\\.)*")', de, re.M)]
    for name in ("index.html", "login.html"):
        html = (STATIC / name).read_text(encoding="utf-8")
        out += [(name, t) for t in re.findall(r">([^<>]+)<", html)]
        out += [(name, t) for t in re.findall(r'(?:placeholder|title|aria-label)="([^"]+)"', html)]
    return out


def test_keine_du_pronomen() -> None:
    treffer = [f"{k}: {v}" for k, v in _deutsche_texte() if _DU.search(v)]
    assert not treffer, "Du-Form in der Oberflaeche:\n" + "\n".join(treffer)


def test_keine_aufforderung_in_du_form() -> None:
    treffer = [f"{k}: {v}" for k, v in _deutsche_texte() if _DU_IMPERATIV.search(v)]
    assert not treffer, "Aufforderung in Du-Form:\n" + "\n".join(treffer)


def test_pruefung_erkennt_du_form() -> None:
    assert _DU.search("was du nicht einträgst") and _DU_IMPERATIV.search("Wähle die Einheiten")
    assert not _DU.search("Klicken Sie auf eine Einheit") and not _DU_IMPERATIV.search("Bitte prüfen:")
