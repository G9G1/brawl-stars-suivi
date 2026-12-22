# Suivi Brawl Stars

- `index.html` : la page (plan et fiches des 111 brawlers).
- `maj.py` : lit le profil toutes les 5 minutes environ, via GitHub Actions.
- Branche `data` : `profil.json`, les derniers trophées connus.

La clé Supercell est dans Settings > Secrets and variables > Actions, sous le nom `BRAWL_API_KEY`. Elle ne doit jamais être écrite dans un fichier.

## Sécurité

- `porte.js` : connexion (identifiant, mot de passe, code à 6 chiffres), session de 8 heures.
- `coffre.py` : les fichiers de la branche `data` sont chiffrés (AES-256-GCM) dès qu'un accès existe. La branche `acces` ne contient que le coffre chiffré par le mot de passe.
- Accès perdu : lancer le workflow « Enregistrer l'accès » avec `vide`, puis recréer un accès. Les données restent chiffrées.
- Si `BRAWL_API_KEY` change, l'ancien historique chiffré n'est plus lisible : le déchiffrer avant.

Projet de fan, sans lien avec Supercell.
