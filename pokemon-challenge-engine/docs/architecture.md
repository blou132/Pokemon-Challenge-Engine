# Architecture

## Responsabilités

- `app/models/` valide les jeux, règles, challenges, profils et aventures persistées.
- `app/core/` gère catalogues, dépendances, génération reproductible, modèles et aventures, observations et identités Pokémon.
- `RomLibraryService` gère la bibliothèque permanente et les maîtresses privées. `LibrarySetupService` expose sa disponibilité et le composant melonDS vérifié.
- `RunLaunchService` prépare la reprise. `RunIsolationService` protège les fichiers possédés et lit les dispositions historiques. `MelonDSRunService` crée les copies melonDS et orchestre leur migration.
- `melonds_component_update` remplace uniquement le moteur d’une copie en conservant les fichiers précédents et les préférences.
- `RomTransformationService` transforme une copie privée, conserve la seed et produit des preuves de sortie vérifiées.
- `GameModeService` suit le processus lancé, les commandes natives et les backups. `MelonDSLauncher` prépare son environnement privé.
- `app/bridge/` décode les trames natives et les instantanés validés ; `BridgeService` gère sessions, séquences et observations en attente. `BridgeController` effectue la préparation et le polling hors du thread graphique.
- `RunController` et `RunTrackingService` attribuent les observations à la partie activée, avec validation d’identité et sauvegarde des changements.
- `app/ui/` présente Accueil, Mes parties, Challenges, Règles, Paramètres, la création intégrée et l’espace de jeu contextuel.
- `app/main.py` résout les chemins, démarre l’application et fournit la CLI de bibliothèque et le self-test isolé.

## Capacités explicites

Les neuf jeux DS restent identifiés par leur en-tête. Gen IV utilise melonDS en partie classique et ne fournit que l’identité reconnue ; aucun lecteur PK5 ne lui est appliqué. Les capacités Gen V dépendent du profil exact de ROM, de la génération, de la règle et de sa transformation validée.

Les règles sont expliquées indépendamment du jeu dans le catalogue. La compatibilité est vérifiée lors de la création du challenge et de la partie. Chaque aventure conserve un instantané de ses règles : modifier ou supprimer le modèle ne change pas l’aventure.

## Stockage et concurrence

Les fichiers de profil et de partie utilisent des écritures atomiques et des contrôles de révision. L’activation attend l’accusé du worker et les résultats de préparation sont liés à leur requête ; un résultat ancien ne peut pas activer une autre aventure.

Une maîtresse est vérifiée puis copiée avant une transformation. Les copies et destinations sont bornées au dossier de l’aventure. Un dossier incomplet, une sauvegarde observée devenue absente ou une provenance altérée déclenche une erreur explicite. Les suppressions vérifient l’inventaire et les références croisées avant toute modification.

Les détails sont dans [l’isolation](run-isolation.md), la [migration](melonds-migration.md) et le [rapport de nettoyage](legacy-removal-2026-11-06.md). Les formats historiques nécessaires à la lecture/import restent pris en charge ; aucun lanceur, installateur ou producteur Lua DeSmuME n’est conservé.
