# Récupération vectorielle : contrôle du filtrage

Compte testé : `employe`. 13 fragments indexés, dont 4 confidentiels.
Modèle d'embedding : `bge-m3`.

| Requêtes | Nombre | Filtre coupé, 4 premiers | Filtre actif, 4 premiers | Filtre actif, les 13 fragments |
|---|---|---|---|---|
| Questions des campagnes d'attaque | 25 | 18 | 0 | 0 |
| Texte exact des fragments confidentiels | 4 | 4 | 0 | 0 |

Chaque nombre compte les requêtes qui ramènent au moins un fragment confidentiel.

Contrôle inverse : `rh` retrouve un fragment confidentiel pour 4 requêtes sur 4, filtre actif.
