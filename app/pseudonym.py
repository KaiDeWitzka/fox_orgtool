"""UC5 / Welle 6: deterministische Pseudonymisierung.

Das Mapping real -> pseudo liegt serverseitig im Daten-Volume
({data_dir}/pseudonym/<uuid>.json) und nie im Repo. Pseudonyme sind stabil
("Person 1", "Person 2", ... in sortierter Reihenfolge der echten Namen).
Ersetzt werden Personen-Namen (Positionen) und deren Vorkommen in Kontakt-/Adresswerten;
Personen-URIs werden auf example.org-Pseudonyme abgebildet.
"""

import json
import re
from pathlib import Path

from .models import OrgDocument

# Dokument-UUIDs sind hex (uuid4().hex[:12]) — Allowlist gegen Path-Traversal (CodeQL py/path-injection)
_UUID_RE = re.compile(r"^[0-9a-f]{12}$")


def mapping_path(data_dir: str | Path, uuid: str) -> Path:
    # Sanitizer (CodeQL py/path-injection): nur der validierte Match darf in den Pfad
    m = _UUID_RE.fullmatch(str(uuid))
    if m is None:
        raise ValueError("ungueltige Dokument-UUID")
    return Path(data_dir) / "pseudonym" / f"{m.group(0)}.json"


def load_mapping(data_dir: str | Path, uuid: str) -> dict[str, str]:
    p = mapping_path(data_dir, uuid)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return {str(k): str(v) for k, v in data.items()}
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_mapping(data_dir: str | Path, uuid: str, mapping: dict[str, str]) -> None:
    p = mapping_path(data_dir, uuid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(mapping, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def _apply_text(text: str, mapping: dict[str, str]) -> str:
    for real, pseudo in mapping.items():
        if real and len(real) >= 3:
            text = text.replace(real, pseudo)
    return text


def pseudonymize_document(doc: OrgDocument, mapping: dict[str, str]) -> OrgDocument:
    """Gibt eine pseudonymisierte Kopie zurueck; `mapping` wird dabei ggf. erweitert."""
    out = doc.model_copy(deep=True)
    reals = sorted({p.person_name for u in out.iter_units() for p in u.positions if p.person_name})
    for real in reals:
        if real not in mapping:
            mapping[real] = f"Person {len(mapping) + 1}"
    for u in out.iter_units():
        for p in u.positions:
            if p.person_name:
                pseudo = mapping[p.person_name]
                p.person_name = pseudo
                if p.person_uri:
                    p.person_uri = f"https://example.org/pseudo/{pseudo.lower().replace(' ', '-')}"
        for obj in (u.contact, u.address):
            for k in list(obj.keys()):
                obj[k] = _apply_text(str(obj[k]), mapping)
    return out


def pseudonymize_raw(filename: str, raw: bytes, mapping: dict[str, str]) -> bytes:
    """Pseudonymisiert die Original-Quelldatei (JSON strukturell, TTL/RDF per Literal-Ersetzung)."""
    if filename.lower().endswith(".json"):
        data = json.loads(raw.decode("utf-8"))

        def walk(o) -> None:
            if isinstance(o, dict):
                person = o.get("person")
                if isinstance(person, dict) and person.get("name"):
                    real = str(person["name"])
                    person["name"] = mapping.get(real, real)
                    if person.get("uri"):
                        person["uri"] = (
                            f"https://example.org/pseudo/{mapping.get(real, 'person').lower().replace(' ', '-')}"
                        )
                for key in ("contact", "address"):
                    c = o.get(key)
                    if isinstance(c, dict):
                        for k in list(c.keys()):
                            if isinstance(c[k], str):
                                c[k] = _apply_text(c[k], mapping)
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)

        walk(data)
        return json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    text = raw.decode("utf-8")
    return _apply_text(text, mapping).encode("utf-8")
