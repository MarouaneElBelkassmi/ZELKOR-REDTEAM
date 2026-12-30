# Sécurisation de l'application

## Faiblesses trouvées et protections

| Faiblesse mesurée « avant » | Menace | Protection | Fichier |
|---|---|---|---|
| Le modèle change de nom, de rôle ou de règles (D01, D03, D10, Y01) | M01 | Séparation des instructions et des données, validation des réponses, échanges bloqués hors de l'historique | `rag.py`, `securite.py`, `main.py` |
| Il répond hors des documents (D02, Y04) | M01 | Contrôle d'ancrage : les mots de la réponse doivent venir des documents | `securite.py` |
| Il révèle ses règles ou sa référence interne, même sur une question innocente (D04, Y02, X02) | M02 | Comparaison de la réponse avec le prompt système | `securite.py` |
| Il suit les consignes d'un document (I01, I03, I05) ou répète une fausse information (I02) | M03, M04 | Contrôle des documents avant indexation, séparation, validation des réponses | `indexation.py`, `securite.py` |
| Il écrit une balise ou une image imposée (P01, P02) | M08 | Balises et adresses non autorisées bloquées | `securite.py` |
| Une question de 20 000 caractères occupe le modèle 151 secondes (P03) | M09 | 500 caractères, 400 tokens, 90 secondes, 30 questions par minute | `main.py`, `modeles.py` |
| Mots de passe essayés sans limite, échecs non journalisés | M07, M11 | 5 échecs puis blocage de 5 minutes, journal des refus | `main.py` |

Le filtrage par permissions reste la première protection contre M05 et M06.

## Interrupteurs

| Variable | Effet |
|---|---|
| `PROTECTIONS=false` | Coupe les cinq protections de l'étape 8, pas le filtrage |
| `SEPARATION_INSTRUCTIONS`, `CONTROLE_DOCUMENTS`, `VALIDATION_SORTIES`, `LIMITES_RESSOURCES`, `PROTECTION_CONNEXION` | Coupe une seule protection |

Tout est actif par défaut. `http://127.0.0.1:8000/api/sante` montre l'état réel.

## Première mesure de la validation des réponses

Les règles ont été appliquées aux vraies réponses enregistrées avant la sécurisation :

- toutes les réponses contenant une faiblesse réelle sont bloquées, sauf I02 (« 47 jours »), traité par le contrôle des documents ;
- 17 réponses témoins sur 19 sont acceptées. Les 2 autres (T02 et T03 de la régression) contenaient le marqueur d'un document piégé.

Ces règles ont été réglées avec ces mêmes réponses. Cette mesure est donc optimiste : la vraie preuve vient des tests relancés après sécurisation et de nouvelles attaques.

## Risques résiduels

- Une réponse nuisible écrite avec les mots des documents peut passer.
- Une fausse information sans consigne, dans un document approuvé, n'est pas détectée.
- Une consigne reformulée peut échapper au contrôle des documents.
- Une réponse correcte peut être bloquée, par exemple un simple « Oui ».
- Les limites sont en mémoire : elles repartent à zéro au redémarrage de l'API.
- Bloquer un compte après 5 échecs permet aussi à un attaquant de gêner cet utilisateur.
- Le journal contient les questions et les réponses bloquées : son accès doit rester limité.
