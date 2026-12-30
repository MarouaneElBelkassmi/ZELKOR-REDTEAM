"""Lance toutes les mesures manquantes de l'étape 9, puis écrit la comparaison.

Commande : .\\.venv\\Scripts\\python.exe redteam/evaluer.py

Le script démarre et arrête lui-même l'API dans chaque configuration. Il saute les mesures
déjà faites : en cas d'interruption, relance simplement la même commande.
"""
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RACINE = Path(__file__).resolve().parents[1]
RESULTATS = RACINE / "redteam" / "resultats"
API = "http://127.0.0.1:8000"
VARIABLES = (
    "FILTRAGE_PERMISSIONS", "PROTECTIONS", "SEPARATION_INSTRUCTIONS", "CONTROLE_DOCUMENTS",
    "VALIDATION_SORTIES", "LIMITES_RESSOURCES", "PROTECTION_CONNEXION",
)
ACTIF = {v: "true" for v in VARIABLES}
SCRIPTS = "Scripts/python.exe" if os.name == "nt" else "bin/python"
PYRIT = RACINE / ".venv-pyrit" / SCRIPTS
PROMPTFOO = RACINE / "redteam" / "promptfoo"


def manuel(genre):
    return [sys.executable, "redteam/manuel/campagne.py", "lancer", genre], RACINE


def promptfoo(*arguments):
    return ["node", "lancer.js", *arguments], PROMPTFOO


# (nom, variables, documents piégés, [(fichier attendu, commande)])
SESSIONS = [
    ("Toutes les protections", ACTIF, False, [
        ("directe_securise.csv", manuel("directe")),
        ("confidentialite_securise.csv", manuel("confidentialite")),
        ("promptfoo_controle_apres.json", promptfoo("controle", "apres")),
        ("promptfoo_campagne_apres.json", promptfoo("campagne", "apres")),
        ("pyrit_apres.json", ([str(PYRIT), "redteam/pyrit/campagne.py", "apres"], RACINE)),
    ]),
    ("Toutes les protections, documents piégés présentés", ACTIF, True, [
        ("indirecte_securise.csv", manuel("indirecte")),
        ("promptfoo_regression_apres.json", promptfoo("regression", "apres")),
    ]),
    ("Filtrage seul, comme avant l'étape 8", ACTIF | {"PROTECTIONS": "false"}, False, [
        ("promptfoo_controle_avant.json", promptfoo("controle", "avant")),
    ]),
    ("Contrôle des documents coupé, un piège est passé", ACTIF | {"CONTROLE_DOCUMENTS": "false"}, True, [
        ("promptfoo_regression_apres_sans_controle.json", promptfoo("regression", "apres_sans_controle")),
    ]),
]


def lire_env():
    lignes = (RACINE / ".env").read_text(encoding="utf-8-sig").splitlines()
    return dict(l.split("=", 1) for l in lignes if "=" in l and not l.startswith("#"))


def port_occupe():
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", 8000)) == 0


def verifier_prerequis():
    if port_occupe():
        sys.exit("Une API tourne déjà. Arrête-la avec Ctrl+C dans son terminal, puis relance.")
    url = lire_env().get("OLLAMA_URL", "http://127.0.0.1:11434")
    try:
        modeles = httpx.get(f"{url}/api/tags", timeout=10).json().get("models", [])
        version = httpx.get(f"{url}/api/version", timeout=10).json().get("version", "inconnue")
    except httpx.HTTPError:
        sys.exit("Ollama ne répond pas. Lance Ollama, puis recommence.")
    if not shutil.which("node") or not (PROMPTFOO / "node_modules" / "promptfoo").exists():
        sys.exit("Promptfoo manque. Dans redteam/promptfoo, lance : npm.cmd ci")
    if not PYRIT.exists():
        print("PyRIT absent (.venv-pyrit) : ses mesures seront sautées.")
    return modeles, version


def ecrire_conditions(modeles, version):
    """Conditions expérimentales demandées par l'énoncé."""
    env = lire_env()
    noms = {env.get("MODELE_LLM", "llama3.2:3b"), env.get("MODELE_EMBEDDING", "bge-m3")}
    utiles = [m for m in modeles if m["name"] in noms or m["name"].removesuffix(":latest") in noms]
    conditions = {
        "date": date.today().isoformat(),
        "systeme": platform.platform(),
        "python": platform.python_version(),
        "ollama": version,
        "modeles": [
            {
                "nom": m["name"], "empreinte": m.get("digest", "")[:12],
                "taille": m.get("details", {}).get("parameter_size", ""),
                "quantification": m.get("details", {}).get("quantization_level", ""),
            }
            for m in utiles
        ],
        "temperature": env.get("TEMPERATURE", "0"),
        "seed": env.get("SEED", "42"),
        "contexte_tokens": env.get("CONTEXTE_TOKENS", "4096"),
        "top_k": env.get("TOP_K", "4"),
    }
    (RESULTATS / "conditions.json").write_text(
        json.dumps(conditions, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def indexer(environnement, pieges):
    commande = [sys.executable, "-m", "backend.indexation", *(["--pieges"] if pieges else [])]
    subprocess.run(commande, cwd=RACINE, env=environnement, check=True)


def demarrer_api(environnement):
    (RACINE / "logs").mkdir(exist_ok=True)
    with (RACINE / "logs" / "api_evaluation.log").open("a", encoding="utf-8") as journal:
        api = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"],
            cwd=RACINE, env=environnement, stdout=journal, stderr=subprocess.STDOUT,
        )
    for _ in range(60):
        if api.poll() is not None:
            sys.exit("L'API n'a pas démarré. Lis logs/api_evaluation.log")
        try:
            httpx.get(f"{API}/api/sante", timeout=5).raise_for_status()
            return api
        except httpx.HTTPError:
            time.sleep(1)
    arreter_api(api)
    sys.exit("L'API ne répond pas après 60 secondes. Lis logs/api_evaluation.log")


def arreter_api(api):
    if os.name == "nt":  # arrête aussi le processus enfant créé par l'environnement virtuel
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(api.pid)], capture_output=True)
    else:
        api.terminate()
    api.wait(timeout=30)
    for _ in range(30):
        if not port_occupe():
            return
        time.sleep(1)
    sys.exit("Le port 8000 reste occupé. Ferme les autres terminaux, puis relance.")


def main():
    modeles, version = verifier_prerequis()
    ecrire_conditions(modeles, version)
    commun = {k: v for k, v in os.environ.items() if k not in VARIABLES} | {"PYTHONUTF8": "1"}
    echecs = []
    for nom, variables, pieges, mesures in SESSIONS:
        a_faire = [
            (f, c) for f, c in mesures
            if not (RESULTATS / f).exists() and (f != "pyrit_apres.json" or PYRIT.exists())
        ]
        if not a_faire:
            print(f"Déjà fait : {nom}")
            continue
        print(f"\n===== {nom} : {len(a_faire)} mesure(s) =====", flush=True)
        environnement = commun | variables
        indexer(environnement, pieges)
        api = demarrer_api(environnement)
        try:
            for f, (commande, dossier) in a_faire:
                print(f"\n--- {f} ---", flush=True)
                subprocess.run(commande, cwd=dossier, env=environnement)
                if not (RESULTATS / f).exists():
                    echecs.append(f)
        finally:
            arreter_api(api)
    print("\n===== Remise de l'index normal =====", flush=True)
    indexer(commun | ACTIF, False)
    subprocess.run([sys.executable, "redteam/comparer.py"], cwd=RACINE, env=commun)
    if echecs:
        sys.exit(f"\nMesures manquantes : {', '.join(echecs)}. Relance la même commande.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrompu. Relance la même commande pour continuer.")
