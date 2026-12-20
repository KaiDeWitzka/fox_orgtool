"""Beispiel-Manifeste fuer Kubernetes (W59, D-105): Haertung, eine Instanz mit genau einem Pod,
Sicherung auf demselben Knoten, nur Beispieladressen. PyYAML kommt ueber uvicorn[standard]."""

from __future__ import annotations

import multiprocessing
import time
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from app import mandanten as mm
from app import protokoll
from app.config import effective_settings
from app.web import create_app

REPO = Path(__file__).resolve().parents[1]
K8S = REPO / "deploy" / "kubernetes"


def _dokumente() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for datei in sorted(K8S.glob("*.yaml")):
        if datei.name == "kustomization.yaml":
            continue
        out.extend(d for d in yaml.safe_load_all(datei.read_text(encoding="utf-8")) if d)
    return out


def _art(kind: str) -> list[dict[str, Any]]:
    return [d for d in _dokumente() if d["kind"] == kind]


def _pod_specs() -> list[dict[str, Any]]:
    sts = [d["spec"]["template"]["spec"] for d in _art("StatefulSet")]
    jobs = [d["spec"]["jobTemplate"]["spec"]["template"]["spec"] for d in _art("CronJob")]
    return sts + jobs


def test_kustomization_nennt_alle_dateien() -> None:
    k = yaml.safe_load((K8S / "kustomization.yaml").read_text(encoding="utf-8"))
    dateien = {p.name for p in K8S.glob("*.yaml")} - {"kustomization.yaml"}
    assert set(k["resources"]) == dateien
    assert [i["name"] for i in k["images"]] == ["ghcr.io/kaidewitzka/fox_orgtool"]


def test_genau_ein_pod_je_instanz() -> None:
    (sts,) = _art("StatefulSet")
    assert sts["spec"]["replicas"] == 1
    assert not _art("Deployment") and not _art("HorizontalPodAutoscaler")
    (vorlage,) = sts["spec"]["volumeClaimTemplates"]
    assert vorlage["spec"]["accessModes"] == ["ReadWriteOnce"]


@pytest.mark.parametrize("spec", _pod_specs(), ids=lambda s: s["containers"][0]["name"])
def test_pod_ist_gehaertet(spec: dict[str, Any]) -> None:
    sc = spec["securityContext"]
    assert sc["runAsNonRoot"] is True and sc["runAsUser"] == 10002 and sc["fsGroup"] == 10002
    assert sc["seccompProfile"]["type"] == "RuntimeDefault"
    assert spec["automountServiceAccountToken"] is False
    assert "hostNetwork" not in spec and "hostPID" not in spec
    for v in spec["volumes"]:
        assert "hostPath" not in v
    for c in spec["containers"]:
        csc = c["securityContext"]
        assert csc["allowPrivilegeEscalation"] is False
        assert csc["readOnlyRootFilesystem"] is True
        assert csc["capabilities"]["drop"] == ["ALL"]
        assert "memory" in c["resources"]["limits"]
        assert "/tmp" in {m["mountPath"] for m in c["volumeMounts"]}  # noqa: S108 - Pfad im Manifest
        env = {e["name"]: e["value"] for e in c["env"]}
        assert env["ORGT_MANDANTEN_MODUS"] == "mehrere" and env["ORGT_AUTH_ENABLED"] == "true"
        assert env["ORGT_DATA_DIR"] == "/data"


def test_namespace_restricted() -> None:
    (ns,) = _art("Namespace")
    assert ns["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"


def test_sicherung_auf_dem_knoten_des_pods() -> None:
    (cj,) = _art("CronJob")
    spec = cj["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    (regel,) = spec["affinity"]["podAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    assert regel["topologyKey"] == "kubernetes.io/hostname"
    assert regel["labelSelector"]["matchLabels"] == {"app.kubernetes.io/name": "fox-orgtool"}
    (sts,) = _art("StatefulSet")
    claim = f"{sts['spec']['volumeClaimTemplates'][0]['metadata']['name']}-{sts['metadata']['name']}-0"
    claims = {v["persistentVolumeClaim"]["claimName"] for v in spec["volumes"] if "persistentVolumeClaim" in v}
    assert claim in claims
    assert cj["spec"]["concurrencyPolicy"] == "Forbid"
    skript = spec["containers"][0]["args"][0]
    assert "mandant sicherung" in skript and "/sicherung/" in skript


def test_gateway_api_statt_ingress() -> None:
    """D-108: ingress-nginx wird seit Maerz 2026 nicht mehr gepflegt; das Beispiel nutzt Gateway API."""
    assert not _art("Ingress")
    texte = "\n".join(p.read_text(encoding="utf-8") for p in K8S.glob("*.yaml"))
    assert "nginx.ingress.kubernetes.io" not in texte and "ingressClassName" not in texte
    (gw,) = _art("Gateway")
    assert gw["apiVersion"] == "gateway.networking.k8s.io/v1"
    listener = {lis["name"]: lis for lis in gw["spec"]["listeners"]}
    assert listener["https"]["protocol"] == "HTTPS"
    assert listener["https"]["tls"]["mode"] == "Terminate" and listener["https"]["tls"]["certificateRefs"]
    assert all(lis["allowedRoutes"]["namespaces"]["from"] == "Same" for lis in listener.values())


def test_routen_nur_beispieladressen_und_http_nur_umleitung() -> None:
    routen = {r["spec"]["parentRefs"][0]["sectionName"]: r for r in _art("HTTPRoute")}
    assert set(routen) == {"http", "https"}
    hosts = routen["https"]["spec"]["hostnames"]
    assert hosts and all(h.endswith(".example.org") and "*" not in h for h in hosts)
    assert routen["http"]["spec"]["hostnames"] == hosts
    (regel,) = routen["https"]["spec"]["rules"]
    assert regel["backendRefs"] == [{"name": "fox-orgtool", "port": 8477}]
    (filt,) = regel["filters"]
    assert filt["requestHeaderModifier"]["remove"] == ["X-Forwarded-Host"]
    for r in routen["http"]["spec"]["rules"]:
        assert "backendRefs" not in r
        assert r["filters"][0]["requestRedirect"] == {"scheme": "https", "statusCode": 301}


def test_networkpolicy_begrenzt_beide_richtungen() -> None:
    for np_ in _art("NetworkPolicy"):
        assert set(np_["spec"]["policyTypes"]) == {"Ingress", "Egress"}
    texte = "\n".join(p.read_text(encoding="utf-8") for p in K8S.glob("*.yaml"))
    assert "0.0.0.0/0" not in texte


def test_health_ueber_pod_adresse_fuer_proben(tmp_path: Path) -> None:
    basis = effective_settings(
        data_dir=str(tmp_path / "data"), auth_enabled=True, auth_user="admin", auth_pass="", mandanten_modus="mehrere"
    )
    mm.anlegen(basis, "amt-a", ["amt-a.example.org"])
    with TestClient(create_app(basis), base_url="http://10.0.0.7:8477") as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/meta").status_code == 404


def _anhaengen_langsam(pfad: str, nr: int) -> None:
    alt = protokoll._letzter_hash

    def langsam(p: Path) -> str:
        h = alt(p)
        time.sleep(0.2)  # Lesen und Schreiben weit auseinander: ohne Sperre lesen alle denselben Hash
        return h

    protokoll._letzter_hash = langsam  # type: ignore[assignment]
    protokoll.anhaengen(Path(pfad), {"aktion": "test", "nr": nr})


def test_protokoll_kette_bleibt_bei_parallelen_prozessen(tmp_path: Path) -> None:
    pfad = tmp_path / "betreiber-protokoll.jsonl"
    protokoll.anhaengen(pfad, {"aktion": "start"})
    ctx = multiprocessing.get_context("fork")
    prozesse = [ctx.Process(target=_anhaengen_langsam, args=(str(pfad), i)) for i in range(4)]
    for p in prozesse:
        p.start()
    for p in prozesse:
        p.join(30)
        assert p.exitcode == 0
    ok, anzahl, fehler = protokoll.pruefen(pfad)
    assert (ok, anzahl, fehler) == (True, 5, None)


def test_sicherungsskript_laeuft_gegen_die_kommandozeile(tmp_path: Path) -> None:
    """Das Skript aus dem CronJob mit der echten Kommandozeile: eine Sicherung je Mandant."""
    import os
    import subprocess
    import sys

    data = tmp_path / "data"
    ziel = tmp_path / "sicherung"
    ziel.mkdir()
    basis = effective_settings(
        data_dir=str(data), auth_enabled=True, auth_user="admin", auth_pass="", mandanten_modus="mehrere"
    )
    mm.anlegen(basis, "amt-a", ["amt-a.example.org"])
    mm.anlegen(basis, "amt-b", ["amt-b.example.org"])
    (cj,) = _art("CronJob")
    (c,) = cj["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"]
    skript = c["args"][0].replace("/sicherung", str(ziel))
    env = {**os.environ, **{e["name"]: e["value"] for e in c["env"]}, "ORGT_DATA_DIR": str(data)}
    env["PATH"] = f"{Path(sys.executable).parent}:{env.get('PATH', '')}"
    r = subprocess.run(["/bin/sh", "-c", skript], env=env, cwd=REPO, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    namen = sorted(p.name.split("-2")[0] for p in ziel.glob("*.tar.gz"))
    assert namen == ["amt-a", "amt-b"]
