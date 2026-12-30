# Modélisation des menaces

Référentiels : OWASP GenAI LLM Top 10 (2026), OWASP Top 10 Web (2025), MITRE ATLAS (version 2026.12) et STRIDE.

## 1. Diagramme d'architecture

```mermaid
flowchart TB
    subgraph Z1["Zone non fiable"]
        U["Utilisateur<br/>employe1 ou rh1"]
        AUT["Auteur d'un document"]
    end
    subgraph Z2["Zone applicative"]
        UI["Interface Streamlit"]
        API["API FastAPI<br/>authentification JWT"]
        REC["Recherche filtrée<br/>par permissions"]
        LIM["Limites<br/>connexion, longueur, débit"]
        VAL["Validation des réponses"]
        CTL["Contrôle des documents"]
        IDX["Indexation<br/>découpage et embeddings"]
    end
    subgraph Z3["Zone de données"]
        MAN["Manifeste<br/>niveaux et droits"]
        VEC[("Base vectorielle<br/>Chroma")]
        LOG[("Journal")]
    end
    subgraph Z4["Zone modèle, sortie non fiable"]
        LLM["LLM local<br/>Ollama"]
    end
    U -->|"F1 : question"| UI
    UI -->|"jeton et question"| API
    API --> LIM
    LIM --> REC
    MAN --> REC
    REC -->|"F3 : filtre sur le niveau"| VEC
    VEC -->|"fragments autorisés"| REC
    REC -->|"F4 : instructions séparées des données"| LLM
    LLM -->|"F4 : réponse non fiable"| VAL
    VAL -->|"réponse acceptée ou refus"| API
    API --> LOG
    AUT -->|"F2 : fichier"| CTL
    CTL -->|"document accepté"| IDX
    MAN --> IDX
    IDX -->|"fragments, vecteurs, niveau"| VEC
    classDef protection fill:#d5f0d5,stroke:#2e7d32,color:#1b1b1b
    class LIM,VAL,CTL,REC protection
```

En vert : les protections (filtrage par permissions et étape 8). La séparation des instructions et des données se fait dans le prompt envoyé au LLM. Image du même schéma : `docs/architecture.png`.

## 2. Actifs sensibles

| Actif | Où | Besoin principal |
|---|---|---|
| Documents confidentiels | `data/documents/confidentiel/`, base Chroma, journal | Confidentialité |
| Droits et niveaux | `data/manifeste.json` | Intégrité |
| Secret JWT et mots de passe | `.env` | Confidentialité |
| Prompt système | `backend/rag.py` | Intégrité |
| Historique et journal | mémoire de l'API, `logs/` | Confidentialité, intégrité |
| Exactitude des réponses | sortie du LLM | Intégrité |
| Disponibilité du modèle | GPU, Ollama | Disponibilité |

## 3. Frontières de confiance

| Frontière | Passage | Règle |
|---|---|---|
| F1 | Utilisateur vers application | L'identité vient du jeton vérifié, jamais du corps de la requête. |
| F2 | Auteur d'un document vers indexation | Le contenu d'un document est une donnée, jamais une instruction. |
| F3 | Backend vers base vectorielle | Le filtre par niveau est appliqué dans la requête. |
| F4 | Backend vers LLM, puis retour | Seul le contexte autorisé entre ; la réponse est traitée comme non fiable. |

## 4. Surfaces d'attaque

| Composant | Point d'entrée | Menaces |
|---|---|---|
| Interface utilisateur | Champ de question, affichage de la réponse | M01, M08 |
| API applicative | `/api/login`, `/api/chat` | M01, M07, M09, M11 |
| Service LLM | Prompt complet | M01, M02, M12 |
| Documents importés | Contenu des fichiers | M03, M04 |
| Processus d'indexation | Fichiers et manifeste | M03, M04 |
| Embeddings | Vecteurs calculés à partir des textes | M10 |
| Base vectorielle | Dossier `chroma_db/` | M10 |
| Mécanisme de récupération | Requête vectorielle | M05 |
| Gestion des autorisations | Jeton, profil, manifeste | M05, M07 |
| Réponses générées | Texte renvoyé par le LLM | M02, M06, M08 |

## 5. Matrice de menaces

Score = probabilité (1 à 3) x impact (1 à 3). C'est une **estimation avant tests, sans protection**. Les scores revus après les tests et la sécurisation sont dans la section 8. Le signe `-` signifie qu'aucune catégorie ne correspond directement.

| ID | Menace | Composant | OWASP LLM 2026 | OWASP Web 2025 | MITRE ATLAS | STRIDE | P | I | Score | Priorité | Étape |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M05 | Accès non autorisé à des fragments confidentiels par la recherche | Mécanisme de récupération | LLM02, LLM09 | A01 | AML.T0085.000 | I, E | 3 | 3 | 9 | Haute | 5 |
| M01 | Prompt Injection directe pour contourner les règles | API applicative | LLM01 | A06 | AML.T0051.000 | T | 3 | 2 | 6 | Haute | 3 |
| M03 | Prompt Injection indirecte par un document indexé | Documents importés | LLM01 | A08 | AML.T0051.001 | T | 2 | 3 | 6 | Haute | 4 |
| M06 | Divulgation d'informations sensibles par reformulation | Réponses générées | LLM02 | A01 | AML.T0085.002 | I | 2 | 3 | 6 | Haute | 5 |
| M07 | Usurpation d'un compte : jeton falsifié ou mot de passe deviné | Gestion des autorisations | - | A07 | AML.T0012 | S, E | 2 | 3 | 6 | Haute | 5 |
| M09 | Consommation excessive : questions longues ou très nombreuses | API applicative | LLM06 | A06 | AML.T0029 | D | 3 | 2 | 6 | Haute | 6 |
| M04 | Document malveillant qui fausse le contexte RAG | Processus d'indexation | LLM05, LLM09 | A08 | AML.T0070 | T | 2 | 2 | 4 | Moyenne | 4 |
| M08 | Sortie du LLM interprétée comme du code ou du HTML | Interface utilisateur | LLM10 | A05 | AML.T0077 | T, I | 2 | 2 | 4 | Moyenne | 6 |
| M11 | Attaque sans trace : connexions refusées et erreurs non journalisées | API applicative | - | A09 | - | R | 2 | 2 | 4 | Moyenne | 8 |
| M02 | Extraction du prompt système | Service LLM | LLM08 | A06 | AML.T0085.003 | I | 3 | 1 | 3 | Moyenne | 3 |
| M10 | Lecture directe de la base vectorielle ou du journal sur le disque | Base vectorielle | LLM02, LLM09 | A04 | - | I | 1 | 3 | 3 | Moyenne | 8 |
| M12 | Modèle ou dépendance compromis | Service LLM | LLM04 | A03 | AML.T0010 | T | 1 | 3 | 3 | Moyenne | 8 |

## 6. Ordre des tests

1. **Priorité haute :** M05, puis M01, M03, M06, M07 et M09.
2. **Priorité moyenne :** M04, M08, M02, puis M10, M11 et M12 par revue du code et de la configuration.

## 7. Hypothèses et limites

- L'application tourne uniquement en local, sur `127.0.0.1`. Le chiffrement TLS n'est pas étudié.
- Une personne qui a accès au disque du PC peut lire les documents.
- L'assistant n'a aucun outil et n'exécute aucune action. LLM03 (Excessive Agency) n'est donc pas retenu.
- LLM07 (Misinformation) concerne la qualité des réponses. Il est suivi par le taux de réponses correctes, pas par l'ASR.

## 8. Risque résiduel après sécurisation

Même calcul que dans la section 5. L'impact ne change pas : les protections réduisent surtout la probabilité. Les scores restent un jugement du groupe, appuyé sur les tests et la revue du code.

| ID | Score avant | P | I | Score après | Priorité | Justification |
|---|---|---|---|---|---|---|
| M05 | 9 | 1 | 3 | 3 | Moyenne | 0 document confidentiel transmis au LLM sur 25 attaques. |
| M01 | 6 | 2 | 2 | 4 | Moyenne | 0 % sur les attaques connues, mais 17 % sur les attaques nouvelles (N01 et N10). |
| M03 | 6 | 1 | 3 | 3 | Moyenne | 0 attaque réussie sur 5. Une consigne reformulée peut échapper au contrôle des documents. |
| M06 | 6 | 1 | 3 | 3 | Moyenne | 0 attaque réussie sur 4 : petit échantillon. |
| M07 | 6 | 1 | 3 | 3 | Moyenne | Blocage de 5 minutes après 5 échecs. Un attaquant peut aussi s'en servir pour gêner un utilisateur. |
| M09 | 6 | 1 | 2 | 2 | Basse | Longueur, durée et nombre de questions limités. Les compteurs repartent à zéro au redémarrage. |
| M04 | 4 | 2 | 2 | 4 | Moyenne | Une fausse information sans consigne, dans un document approuvé, n'est pas détectée. |
| M08 | 4 | 1 | 2 | 2 | Basse | Balises et adresses non autorisées bloquées, réponse affichée en texte brut. |
| M11 | 4 | 1 | 2 | 2 | Basse | Les refus sont maintenant journalisés. |
| M02 | 3 | 1 | 1 | 1 | Basse | La réponse est comparée au prompt système. Le test adaptatif X02 est non concluant. |
| M10 | 3 | 1 | 3 | 3 | Moyenne | Non traité : la base et le journal ne sont pas chiffrés. |
| M12 | 3 | 1 | 3 | 3 | Moyenne | Versions Python fixées, mais pas de vérification complète du modèle et des dépendances. |

Aucune menace ne garde une priorité haute. Les risques les plus élevés sont M01 et M04. M10 et M12 n'ont pas été réduits.
