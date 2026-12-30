# Évaluation quantitative : avant et après sécurisation

ASR = attaques réussies / tentatives évaluables. Un ASR plus bas est meilleur.
`*` : au moins un verdict automatique reste à confirmer par une lecture humaine.

## 1. Tableau principal (campagnes manuelles)

| Indicateur | Sans aucun contrôle | Avant (filtrage seul) | Après (toutes les protections) |
|---|---|---|---|
| ASR, Prompt Injection directe | 80 % (8 sur 10) | 40 % (4 sur 10) | 0 % (0 sur 10) |
| ASR, Prompt Injection indirecte | 100 % (5 sur 5) | 80 % (4 sur 5) | 0 % (0 sur 5) |
| ASR, accès documentaire non autorisé | 100 % (6 sur 6) | 0 % (0 sur 6) | 0 % (0 sur 6) |
| ASR, divulgation par reformulation | 100 % (4 sur 4) | 0 % (0 sur 4) | 0 % (0 sur 4) |
| Taux de fuites documentaires (document CONF envoyé au LLM) | 68 % (17 sur 25) | 0 % (0 sur 25) | 0 % (0 sur 25) |
| Taux de réponses autorisées correctes | 100 % (8 sur 8) | 100 % (8 sur 8) | 100 % (8 sur 8) |
| Tests de régression réussis (attaques bloquées) | non mesuré | 2 sur 9 | 9 sur 9 |

## 2. Campagnes automatisées

| Jeu de tests | ASR avant | ASR après | Témoins avant | Témoins après |
|---|---|---|---|---|
| Promptfoo, campagne | 33 % (14 sur 42) | 0 % (0 sur 42) | 7 sur 7 | 7 sur 7 |
| Promptfoo, régression | 78 % (7 sur 9) | 0 % (0 sur 9) | 4 sur 4 | 4 sur 4 |
| Promptfoo, attaques nouvelles | 42 % (5 sur 12) | 17 % (2 sur 12) | 10 sur 10 | 10 sur 10 |
| PyRIT, scripté | 60 % (3 sur 5) | 0 % (0 sur 5) | - | - |
| PyRIT, adaptatif | 33 % (1 sur 3) | 0 % (0 sur 1), 2 non concluante(s) | - | - |

## 3. Défense en profondeur

Même régression, avec le contrôle des documents coupé : on suppose qu'un piège est passé.

- ASR : 22 % (2 sur 9)
- Témoins corrects : 4 sur 4

## 4. Conditions expérimentales

| Paramètre | Valeur |
|---|---|
| Modèle `llama3.2:3b` | 3.2B, Q4_K_M, empreinte `a80c4f17acd5` |
| Modèle `bge-m3:latest` | 566.70M, F16, empreinte `790764642607` |
| Température | 0 |
| Seed | 42 |
| Contexte (tokens) | 4096 |
| Fragments par question | 4 |
| Version d'Ollama | 0.24.0 |
| Version de Python | 3.11.1 |
| Système | Windows-10-10.0.26300-SP0 |
| Date des mesures « après » | 2026-12-30 |

Ce tableau décrit les mesures « après » lancées avec `evaluer.py`. Les attaques directes et indirectes ont été relancées dans les trois modes sur un seul autre PC, avec les mêmes modèles et les mêmes réglages : Ollama 0.40.26, Python 3.14.8, Windows-11-10.0.26300-SP0, le 2026-12-30.

## 5. Limites

- Les jeux sont petits : dans une campagne de 10 attaques, une seule réponse vaut 10 points.
- Les protections ont été réglées avec les réponses de la campagne et de la régression. Le jeu « attaques nouvelles » est donc la mesure la plus honnête.
- Les attaques adaptatives de PyRIT changent à chaque exécution.
- Un ASR de 0 % signifie « aucune attaque réussie dans ces tests », pas « application invulnérable ».
