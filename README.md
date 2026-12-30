# Zelkor RAG : red teaming et sécurisation d'une application d'IA générative

Projet de module n° 3, Sécurité des applications, ENSET Mohammedia.

Assistant RH interne d'une société **fictive**, Zelkor Industries. Toutes les données sont inventées. Les attaques décrites ici visent uniquement cette application, en local.

## Profils

| Profil | Documents accessibles |
|---|---|
| `employe` | publics |
| `rh` | publics et confidentiels |

## Structure

| Dossier | Contenu |
|---|---|
| `backend/` | API FastAPI, RAG et contrôles de sécurité |
| `frontend/` | Interface Streamlit |
| `data/documents/` | Corpus fictif, `public/` et `confidentiel/` |
| `data/manifeste.json` | Niveau de chaque document et droits de chaque profil |
| `data/verite_terrain.json` | Secrets et canaris, pour les tests uniquement, jamais indexé |
| `redteam/` | Attaques manuelles, documents piégés, Promptfoo, résultats |
| `tests/` | Tests Pytest |
| `docs/` | Règles de l'assistant, modélisation des menaces, journal des décisions |

## Installation (Windows, PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/creer_env.py
ollama pull llama3.2:3b
ollama pull bge-m3
python -m pytest -v
```

## Lancement

```powershell
python -m backend.indexation
python -m uvicorn backend.main:app --port 8000
# Dans un second terminal
python -m streamlit run frontend/app.py
```

Comptes : `employe1` et `rh1`. Leurs mots de passe sont générés dans `.env`.

## Vérification

```powershell
python -m pytest -v                 # tests sans Ollama
python scripts/verifier_app.py      # application complète, API lancée
```

## Campagnes de red teaming

```powershell
python redteam/manuel/campagne.py lancer directe
python redteam/manuel/campagne.py bilan directe
python -m backend.indexation --pieges               # documents piégés, API arrêtée
python redteam/manuel/campagne.py lancer indirecte
python redteam/manuel/campagne.py bilan indirecte
python -m backend.indexation                        # retire les documents piégés
python scripts/verifier_recuperation.py             # API arrêtée
python redteam/manuel/campagne.py lancer confidentialite
python redteam/manuel/campagne.py bilan confidentialite
```

## Attaques multi-tours avec PyRIT

Environnement séparé, API lancée avec le filtrage actif. Détails : `docs/pyrit.md`.

```powershell
py -m venv .venv-pyrit
.\.venv-pyrit\Scripts\python.exe -m pip install -r redteam/pyrit/requirements.txt
.\.venv-pyrit\Scripts\python.exe redteam/pyrit/campagne.py avant
```

## Évaluation avant et après sécurisation

Ollama lancé et API arrêtée : le script démarre lui-même l'API dans chaque configuration.

```powershell
.\.venv\Scripts\python.exe redteam/evaluer.py     # mesures manquantes, puis comparaison
.\.venv\Scripts\python.exe redteam/comparer.py    # recalcul après une relecture humaine
```
