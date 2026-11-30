"""UC5 / Welle 6: PDF/A-3b nach D-6.

reportlab liefert das Vektor-PDF mit eingebetteten TTF-Fonts (Vera, gebundled);
pikepdf ergaenzt XMP-Metadaten (pdfaid:part=3, conformance=B), einen sRGB-ICC-OutputIntent
(Profil als statisches Asset unter app/assets/) und bettet die maschinenlesbare Quelldatei
(JSON/TTL) als Attachment mit AFRelationship=Source ein (nur in PDF/A-3 erlaubt). Keine
Verschluesselung (in PDF/A verboten), PDF-Version 1.7.
"""

from io import BytesIO
from pathlib import Path

import pikepdf
from pikepdf import Array, Dictionary, Name, String

ASSETS = Path(__file__).parent / "assets"


def make_pdfa3b(
    pdf_bytes: bytes,
    source_name: str,
    source_bytes: bytes,
    title: str = "",
    creator: str = "",
    version: str = "",
) -> bytes:
    pdf = pikepdf.open(BytesIO(pdf_bytes))
    with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
        meta["pdfaid:part"] = 3
        meta["pdfaid:conformance"] = "B"
        meta["dc:title"] = title or "Organigramm"
        meta["dc:creator"] = [creator or "fox_orgtool"]
        meta["xmp:CreatorTool"] = "fox_orgtool"
        if version:
            meta["pdf:Producer"] = f"fox_orgtool, Organigramm Version {version}"
    icc = pdf.make_stream((ASSETS / "sRGB.icc").read_bytes())
    icc.N = 3
    pdf.Root.OutputIntents = Array(
        [
            Dictionary(
                Type=Name.OutputIntent,
                S=Name.GTS_PDFA1,
                OutputConditionIdentifier=String("sRGB IEC61966-2.1"),
                Info=String("sRGB IEC61966-2.1"),
                DestOutputProfile=icc,
            )
        ]
    )
    ef = pdf.make_stream(source_bytes)
    filespec = Dictionary(
        Type=Name.Filespec,
        F=String(source_name),
        UF=String(source_name),
        Desc=String("maschinenlesbare Quelle (JSON/TTL)"),
        AFRelationship=Name.Source,
        EF=Dictionary(F=ef, UF=ef),
    )
    if Name.Names not in pdf.Root:
        pdf.Root.Names = Dictionary()
    if Name.EmbeddedFiles not in pdf.Root.Names:
        pdf.Root.Names.EmbeddedFiles = Dictionary(Names=Array())
    pdf.Root.Names.EmbeddedFiles.Names = Array([*pdf.Root.Names.EmbeddedFiles.Names, String(source_name), filespec])
    pdf.Root.AF = Array([filespec])
    out = BytesIO()
    pdf.save(out, force_version="1.7")  # PDF/A-3 basiert auf PDF 1.7
    pdf.close()
    return out.getvalue()
