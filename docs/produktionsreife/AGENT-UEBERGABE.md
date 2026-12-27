<!-- Session-Brief: NUR für neue Chats. Nicht normativ — das Protokoll steht in UEBERGABE.md.
     Erste Nachricht siehe KONTEXT.md. -->

# AGENT-UEBERGABE — <projekt> (Stand <datum>)

## 1. Repos und Pfade

- `<owner>/<projekt-repo>` (<public|privat>) — App-Code, lokal `/workspace/github__<owner>__<projekt-repo>`
- `<owner>/<runtipi-store>` (z. B. `foxhole`) — Runtipi-App-Store; Flow: `<projekt-repo>` →
  `<runtipi-store>` direkt
- Scope dieser Session: `<nur dieses Repo / …>`

## 2. Grundregeln (stehend, von Kai)

- Präzedenz: Chat-Anweisung von Kai > `UEBERGABE.md` > dieser Brief.
- Agent merged/taggt nie auf `main` und löscht nie Branches; Push nur auf den Arbeits-Branch +
  Draft-PR, Kai merged im UI und löscht den Arbeits-Branch danach (Ruleset verlangt
  Human-Approval). Release nur auf explizite Anweisung.
- Deutsch, Conventional Commits (Umlaute im Betreff `ae/oe/ue/ss`), `Co-authored-by`-Trailer.
- Keine echten Daten oder echten Netze committen/scannen — nur Platzhalter und `<TEST_SUBNETZ>`.
- BSI-Grundschutz + DSGVO + BITV 2.0 / WCAG 2.1 AA; Design-Guides (emilkowalski/skills,
  pbakaus/impeccable) nur für UI/Animation. Bei jedem Merge Doku + CHANGELOG aktualisieren;
  gehärtetes Image aktuell halten.
- BSI-Anforderungen aus der Stand-der-Technik-Bibliothek
  (<https://github.com/BSI-Bund/Stand-der-Technik-Bibliothek>: Grundschutz++,
  Lieferkettensicherheit, Webserver, Mindeststandard TLS), Zitierweise siehe `UEBERGABE.md` 11.

## 3. Architektur-Kurzmap

- `<wo liegt was: Version, Settings, Scanner, Dockerfile, Gate, CI, Rulesets>`

## 4. Arbeitsablauf

1. Branch `vibe/<slug>-<session>` von `origin/main`.
2. Änderungen + Tests; `bash scripts/gate.sh` muss grün sein; Doku aktualisieren.
3. Commit (einzeln stagen, nie `git add -A`), push, Draft-PR; PR-URL an Kai melden, CI beobachten,
   Fehler fixen.
4. Review-Runde bei verhaltensändernden Wellen: `docs/produktionsreife/review.md` (siehe UEBERGABE 9.6).
5. Release nur auf Anweisung von Kai: Rückweg prüfen (`pruefliste-review.md` Abschnitt 4) →
   Bump-PR → Kai merged → Tag `v<version>` → Release-Assets
   (SBOM, Trivy-Report) + Image-Digest verifizieren → Runtipi-Store nachziehen.
6. Wellen starten erst nach Go von Kai.

## 5. Sandbox-Quirks

- `<…>` (z. B.: `/tmp` wird zwischen Befehlen geleert; Shell ist dash, kein bash; Backticks in
  Inline-Strings werden ausgeführt; mutierende `gh api -X PUT/POST/DELETE` blockiert; App-Token
  kann nicht mergen)

## 6. Offenes / Backlog

- `<offene Issues/PRs, nächste Welle, bekannte Fallen>`
