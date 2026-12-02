"""UC10 / Welle 14: hochgeladene PDFs nachtraeglich barrierefrei machen (BITV 2.0 / PDF/UA).

Ansatz 2 aus docs/01-anforderungen.md (W14): Tagging des vorhandenen PDFs mit pikepdf -
Dokumenttitel (DocInfo + XMP dc:title), Sprache (/Lang + dc:language), MarkInfo/Marked,
Strukturbaum (StructTreeRoot, falls fehlend) und Lesereihenfolge (/Tabs /S je Seite).
Vollstaendiges Inhalts-Tagging bleibt dem Re-Render aus der maschinenlesbaren Quelle
vorbehalten (W13 / UC 9). Verschluesselte PDFs werden abgelehnt (mit leerem Passwort
nicht lesbar -> ParseError in parsers).
"""

from io import BytesIO

import pikepdf
from pikepdf import Array, Dictionary, Name, String

DEFAULT_LANG = "de"


class PdfRemediationError(ValueError):
    """Fehler mit oeffentlich weitergebbarer Meldung (wie ParseError in parsers).

    `public` enthaelt weder Dateiinhalt noch Exception-/Stacktrace-Text
    (CodeQL py/stack-trace-exposure): nur feste Texte."""

    def __init__(self, public: str) -> None:
        super().__init__(public)
        self.public = public


def pdf_title(raw: bytes) -> str:
    """Titel aus DocInfo/XMP; leer wenn keiner gesetzt. ValueError bei ungueltigem/verschluesseltem PDF."""
    try:
        pdf = pikepdf.open(BytesIO(raw))
    except pikepdf.PasswordError:
        raise PdfRemediationError("PDF ist verschluesselt") from None
    except pikepdf.PdfError:
        raise PdfRemediationError("keine gueltige PDF-Datei") from None
    with pdf:
        title = str(pdf.docinfo.get("/Title") or "").strip()
        if title.lower() == "untitled":  # reportlab-Default, kein echter Titel
            title = ""
        if not title:
            with pdf.open_metadata() as meta:
                title = str(meta.get("dc:title") or "").strip()
        return title


def remediate_pdf(raw: bytes, title: str = "") -> tuple[bytes, dict[str, object]]:
    """Remediert ein PDF barrierefrei; liefert (neue PDF-Bytes, Pruefbericht).

    Bericht: title, lang, marked, struct_tree (neu angelegt), tabs (Seiten mit /Tabs /S),
    pages. ValueError bei ungueltigem/verschluesseltem PDF (oeffentlich weitergebbar)."""
    try:
        pdf = pikepdf.open(BytesIO(raw))
    except pikepdf.PasswordError:
        raise PdfRemediationError("PDF ist verschluesselt") from None
    except pikepdf.PdfError:
        raise PdfRemediationError("keine gueltige PDF-Datei") from None
    with pdf:
        root = pdf.Root
        lang = str(root.get("/Lang") or "").strip() or DEFAULT_LANG
        root.Lang = String(lang)
        if Name.MarkInfo in root:
            root.MarkInfo.Marked = True
            marked = True
        else:
            root.MarkInfo = Dictionary(Marked=True)
            marked = True
        created_tree = Name.StructTreeRoot not in root
        if created_tree:
            # minimale Wurzel; vollstaendiges Tagging der Inhalte folgt mit W13 (Re-Render)
            root.StructTreeRoot = Dictionary(
                Type=Name.StructTreeRoot,
                K=Array([Dictionary(Type=Name.StructElem, S=Name.Document, K=Array())]),
                RoleMap=Dictionary(),
            )
        tabs = 0
        for page in pdf.pages:
            page.Tabs = Name("/S")  # Lesereihenfolge = Seitenstruktur
            tabs += 1
        title = title or str(pdf.docinfo.get("/Title") or "").strip() or "PDF"
        pdf.docinfo[Name("/Title")] = String(title)
        with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
            meta["dc:title"] = title
            meta["dc:language"] = [lang]
            meta["xmp:CreatorTool"] = "fox_orgtool (barrierefrei remediiert, W14)"
        out = BytesIO()
        pdf.save(out)
        report: dict[str, object] = {
            "title": title,
            "lang": lang,
            "marked": marked,
            "struct_tree": created_tree,
            "tabs": tabs,
            "pages": len(pdf.pages),
        }
        return out.getvalue(), report
