# KONTEXT — Standard-Kontextfenster für neue Chats (gilt für alle teilnehmenden KIs)

## Erste Nachricht an die KI (copy & paste)

> Lies `docs/produktionsreife/KONTEXT.md`, `docs/produktionsreife/AGENT-UEBERGABE.md` und
> `docs/produktionsreife/UEBERGABE.md` (Abschnitte 9–11). Arbeite danach. Starte keine Welle ohne
> explizites Go von Kai.

## Was außerdem im Kontext stehen muss (Reihenfolge = Präzedenz)

1. **Projektkontext von Kai** (Chat-Anweisung, höchste Präzedenz) — `<PROJEKTKONTEXT>`: Ziel und
   Anforderungen, Constraints (BSI-Grundschutz nach der BSI Stand-der-Technik-Bibliothek
   (BSI-Bund/Stand-der-Technik-Bibliothek: Grundschutz++, Lieferkettensicherheit, Webserver,
   Mindeststandard TLS), DSGVO, BITV 2.0 / WCAG 2.1 AA, Design-Guides
   (emilkowalski/skills, pbakaus/impeccable) nur für UI/Animation), Lieferung als Docker-Container
   mit allen Abhängigkeiten im Repo, Flow
   `<projekt-repo>` → Runtipi-Store (z. B. `foxhole`), Wellen starten nur auf Signal von Kai, Rollen
   der KIs (Vibe = Autor, Claude = Review über `docs/produktionsreife/review.md`, Ergebnis wird
   wieder eingelesen), Kontrolle über CI-Pipeline und Merge-Prozess, bei jedem Merge Doku + SBOM +
   Release-Infos + Sicherheitsscan-Bericht aktualisieren und gehärtetes Image prüfen.
2. **Session-Brief** `AGENT-UEBERGABE.md` (nur für neue Chats): Repo-Map, lokale Pfade,
   Sandbox-Quirks, Branch-/Gate-/Commit-Konventionen.
3. **Protokoll** `UEBERGABE.md` (Abschnitte 9–11; in Projekt-Repos als Abschnitt 9/10 eines
   größeren Übergabedokuments eingebettet).
4. **Kampagnenstand** `STAND.md` (max. eine Bildschirmseite).
5. **Status**: `checkliste.html` (nur der `<script id="daten">`-Datenblock), offene PRs/Issues,
   offene `review.md`.
6. **Wave-Status**: laufende Welle + Go von Kai.

## Was nicht voll ins Kontextfenster geladen wird

Dokumente über ~400 Zeilen nur per `grep` + Zeilenbereich nachladen (UEBERGABE 9.4 „erst finden,
dann lesen“). Nach jedem Wellen-Commit den eigenen Kontext verdichten bzw. neue Sitzung starten und
`STAND.md` neu lesen (UEBERGABE 9.8).
