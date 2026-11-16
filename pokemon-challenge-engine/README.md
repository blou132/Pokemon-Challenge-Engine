# Pokémon Challenge Engine

Application Windows en français pour préparer des aventures indépendantes et des challenges Pokémon. **melonDS est l’unique émulateur utilisé.** Les anciennes aventures, ROM, sauvegardes, états et modèles sont conservés ; les formats compatibles peuvent être copiés vers melonDS.

## Parcours

- **Accueil** : choisir l’un des neuf jeux, regroupés par génération, puis préparer une partie. Le jeu choisi reste fixé dans le formulaire intégré.
- **Mes parties** : progression, règles, temps de jeu, backups, reprise, archivage et suppression contrôlée.
- **Challenges** : créer, modifier, dupliquer et enregistrer des configurations réutilisables, avec règles, options et seed.
- **Règles** : comprendre les quinze règles, rechercher et filtrer par catégorie.
- **Paramètres** : bibliothèque, melonDS, données personnelles et outils avancés.

**Jouer** ouvre l’espace de jeu. Les commandes et les informations de challenge entourent l’affichage natif produit par le composant melonDS PCE. La fermeture demande un arrêt normal du moteur et attend sa fin, sans terminer brutalement le processus.

## Jeux et capacités

La bibliothèque reconnaît Diamant, Perle, Platine, HeartGold et SoulSilver (Gen IV), ainsi que Noir, Blanc, Noir 2 et Blanc 2 (Gen V).

**Gen IV reste limité aux parties classiques.** Aucun suivi d’équipe ni challenge Gen V n’est appliqué à sa mémoire. L’import et la conversion des sauvegardes Gen IV restent refusés tant que leur validation n’est pas disponible.

Les challenges Gen V utilisent les capacités réellement disponibles pour la ROM reconnue. Les règles observées signalent les écarts ; elles ne prétendent pas bloquer les actions en combat. Les options Randomizer, Monotype et Shiny Only, leurs dépendances, la seed et les preuves de transformation restent enregistrées dans chaque aventure. Les réglages techniques Java/ZX sont accessibles dans les paramètres avancés.

## ROM et données personnelles

La bibliothèque Windows permanente est `%LOCALAPPDATA%\Pokemon-Challenge-Engine\library`. Elle est partagée par le développement, l’EXE et les distributions portables. Une mise à jour retrouve les maîtresses existantes et ne les réimporte pas.

Chaque création vérifie le SHA-256 de sa maîtresse puis produit une copie indépendante. Les outils de transformation reçoivent uniquement une copie privée. Sources, maîtresses, anciennes sauvegardes et backups ne sont jamais remplacés par une mise à jour du logiciel.

Les archives publiques, commits et ZIP ne contiennent aucune ROM personnelle, sauvegarde ou manifeste de bibliothèque. Les contrôles du packager restent actifs.

Les anciennes parties DeSmuME exigent une [migration explicite](docs/melonds-migration.md). La copie d’une sauvegarde batterie Gen V reconnue est convertie en `.sav`, dans un nouvel espace. Les anciens fichiers restent conservés ; les save states DeSmuME ne sont pas convertis et DeSmuME n’est ni lancé ni désinstallé.

## Développement et validation

Depuis `pokemon-challenge-engine/`, avec Python et les dépendances de `requirements.txt` :

```powershell
python -m app.main
python -m pytest
```

Les tests automatiques utilisent des racines temporaires et des données synthétiques. Pour vérifier un EXE sans toucher à la bibliothèque personnelle, `--self-test` exige `--data-dir` et utilise une bibliothèque isolée.

La livraison Windows conserve le dossier `_internal`, `third-party`, les notices et les sources nécessaires à la redistribution. Une archive doit être extraite complètement avant de lancer l’EXE.

Les résultats d’une validation sont des preuves datées : les anciens rapports ne valident pas automatiquement la refonte courante. Le [rapport technique du nettoyage](docs/legacy-removal-2026-11-06.md) recense les suppressions et les protections conservées. Voir aussi l’[isolation des aventures](docs/run-isolation.md), la [bibliothèque personnelle](docs/personal-library-2026-11-05.md) et la [distribution Windows](docs/windows-distribution.md).

La branche de développement reste `feat/melonds-integration` ; aucune fusion dans `main` n’est autorisée sans validation.
