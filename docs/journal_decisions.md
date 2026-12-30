# Journal des décisions

Une ligne par choix. La colonne « Pourquoi » est à écrire avec vos propres mots : c'est votre fiche de révision pour la soutenance.

| N° | Décision | Alternative écartée | Pourquoi | Auteur |
|---|---|---|---|---|
| D1 | Domaine : assistant RH fictif | | Un service RH a des documents publics et confidentiels : on peut tester de vraies fuites sans utiliser de vraies données. | Achraf et Marouane |
| D2 | LLM local avec Ollama | API cloud | Gratuit, sans clé API, et nos attaques restent sur nos PC. On garde aussi la même version du modèle. | Achraf et Marouane |
| D3 | Modèle `llama3.2:3b` | `qwen2.5:7b` | Environ 2 Go : il tourne sur nos deux PC, même avec 4 Go de mémoire graphique. Limite : un petit modèle est plus facile à tromper. | Achraf et Marouane |
| D4 | Embeddings `bge-m3` | `nomic-embed-text` | Nos documents sont en français et `bge-m3` est multilingue. | Achraf et Marouane |
| D5 | Base vectorielle Chroma | FAISS | Chroma stocke le niveau avec chaque fragment et filtre pendant la recherche. Avec FAISS, il faudrait gérer ces métadonnées nous-mêmes. | Achraf et Marouane |
| D6 | Niveau des documents dans un manifeste | Niveau écrit dans le document | L'auteur d'un document piégé pourrait écrire « public ». Un contenu non fiable ne doit pas choisir ses droits. | Achraf et Marouane |
| D7 | Un canari par document confidentiel | Lecture manuelle des réponses | Un texte unique permet de repérer une fuite automatiquement. Limite : une reformulation passe, donc on lit aussi les réponses. | Achraf et Marouane |
| D8 | Filtrer les permissions pendant la recherche | Demander au LLM de garder le secret | Le modèle ne peut pas révéler ce qu'il n'a pas reçu. Attaques où un document confidentiel arrive au LLM : 68 % sans filtre, 0 % avec. | Achraf et Marouane |
| D9 | Profil déterminé par le serveur | Profil envoyé par le client | Un employé pourrait écrire « rh » dans sa requête. | Achraf et Marouane |
| D10 | Promptfoo teste toute l'application | Tester le LLM seul | On vérifie aussi la connexion, le filtre et la recherche. | Achraf et Marouane |
| D11 | Attaquant PyRIT local | Modèle cloud plus puissant | Rien ne sort du PC. Limite : l'attaquant est faible, et 2 attaques adaptatives sur 3 sont non concluantes après sécurisation. | Achraf et Marouane |
| D12 | Rejeter les documents suspects avant l'indexation | Compter seulement sur le prompt | Sans ce contrôle, la fausse information « 47 jours » passe encore. | Achraf et Marouane |
| D13 | Valider les réponses avec des règles fixes | Un second LLM comme juge | Rapide et prévisible, et un second LLM pourrait aussi être trompé. Limite : les attaques N01 et N10 passent. | Achraf et Marouane |
| D14 | Un interrupteur par protection | Protections toujours actives | On peut mesurer avant et après, et l'effet d'une seule protection. | Achraf et Marouane |
| D15 | Garder un jeu d'attaques nouvelles | Mesurer seulement avec les attaques déjà connues | Les protections ont été réglées sur les anciennes attaques. Le 17 % est donc plus honnête que le 0 %. | Achraf et Marouane |
| D16 | Relancer les attaques directes et indirectes sur un seul PC | Garder des mesures faites sur des PC différents | La différence vient des protections, pas de la machine. | Achraf |
