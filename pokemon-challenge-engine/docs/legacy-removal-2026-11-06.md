# Nettoyage du moteur et compatibilité historique — 6 novembre 2026

Ce document décrit le lot backend de la refonte. Il ne constitue pas une validation de gameplay, de performances ni de l’EXE final.

## Suppressions effectives

Les lanceurs DeSmuME, la découverte RetroBat/DeSmuME, l’installation et l’autoload Lua, leurs téléchargements, l’inspection PE dédiée et les éditeurs de réglages DeSmuME ont été retirés. Les scripts `lua/` et le diagnostic CLI qui les exécutait ont également été retirés. Le packager et le self-test n’exigent et n’embarquent plus ces ressources.

`LibrarySetupService` est indépendant de l’ancien service d’installation. Une bibliothèque vide présente les neuf emplacements disponibles et propose l’import local ; elle ne déclenche aucune découverte d’un autre émulateur. Les profils de lancement neufs utilisent melonDS. `GameModeService` et `RunLaunchService` refusent les anciens profils exécutables et demandent leur migration.

La préparation de la passerelle est exclusivement native. Le protocole commun et ses validations strictes restent nécessaires aux observations, à l’identité des Pokémon, aux données historiques et au suivi melonDS. Les simples descripteurs de formats historiques ne constituent pas un lanceur ou une passerelle Lua.

## Compatibilité conservée

- Lecture des anciens profils et configurations, sans modification au chargement.
- Import additif des anciennes installations, avec relocalisation des seules copies et refus des chemins ambigus, liens, collisions et empreintes incorrectes.
- Parseur INI limité à la compatibilité d’import (`legacy_ini.py`), sans éditeur d’émulateur ni exécution.
- Migration des parties Gen V isolées ou anciennes : copie de la ROM vérifiée, conversion stricte des sauvegardes batterie `.dsv`/`.sav`, conservation du JSON original, de l’historique, des règles et de l’ancien environnement.
- Conservation des save states historiques, sans prétendre les convertir.
- Bibliothèque permanente, neuf maîtresses, sauvegardes et backups inchangés.

Une sauvegarde brute Gen V doit mesurer exactement 512 Kio. Une DSV doit avoir le conteneur v0 reconnu, la taille attendue et le footer vérifié. Toute ambiguïté interdit la conversion. L’import Gen IV demeure refusé.

## Mise à jour des copies melonDS

Le composant installé doit être vérifié par l’allowlist du manifeste, ses empreintes et sa déclaration d’affichage natif. Lors de la reprise, une ancienne copie melonDS peut recevoir ce composant. L’ancien dossier `emulator` et son manifeste sont conservés sous `component-history/<identifiant>/`. Les préférences portables sont recopiées ; la ROM, les sauvegardes, les save states et les backups restent à leur place et ne sont pas réécrits.

La préparation vérifie la copie avant promotion, refuse un moteur en cours, contrôle les modifications concurrentes et restaure l’ancien moteur/manifeste si la validation finale échoue. Un ancien exécutable encore en cours interdit aussi la suppression de l’aventure.

La fermeture courante utilise la commande native `close` liée à la session, au PID et à la ROM. Les anciennes versions sans cette commande reçoivent seulement `WM_CLOSE` sur leur fenêtre possédée. Aucun arrêt forcé n’est ajouté.

## Tests retirés et protections reprises

| Ancien périmètre retiré | Couverture conservée ou remplacée |
| --- | --- |
| Installation Lua, téléchargement DLL, découverte DeSmuME/RetroBat et autoload | `test_melonds_only`, `test_library_integration`, tests de bibliothèque et du composant vérifié : absence de fallback, intégrité, source privée et erreurs explicites |
| Production Lua et ses permutations de données Gen V | `test_melonds_bridge` : déchiffrement PK5, 32 permutations, formes, profils/identités, messages natifs et refus des données incorrectes ; tests de protocole, identité et formes conservés |
| Préparation de `connect.lua` | `test_emulator_service` : en-tête exact, lecture seule de la ROM, sessions distinctes, arrêt de l’ancienne session, absence de lancement sur une ROM incorrecte |
| Édition des contrôles/graphismes DeSmuME | Tests natifs de commandes ; `test_legacy_ini` conserve les garanties d’encodage, de préservation des lignes et de refus des sections/clés ambiguës pour l’import |
| Isolation et reprise par l’ancien moteur | `test_run_isolation` et `test_run_randomizer_isolation` exécutent désormais la préparation melonDS : copies distinctes, identité, empreintes, refus des chemins croisés, rollback, publication durable, concurrence et provenance des transformations |
| Fixtures fabriquant un environnement via les services DeSmuME | `synthetic_runs` fournit un composant melonDS synthétique ; `legacy_run_fixtures` construit uniquement des données historiques pour les tests de migration |
| Hypothèse de buffers DeSmuME limitant les chemins ROM | Tests de préparation d’archives conservés, dont traversées, ambiguïtés, collisions, tailles bornées, cache altéré et conservation des sources ; le nouveau test de chemin long n’applique plus cette limite retirée |
| Assistant d’installation et réglages DeSmuME (`test_first_run_ui`, `test_automatic_installation_ui`, anciens `ControlsPage` et `GraphicsPage`) | `test_automatic_startup`, `test_settings_page`, `test_rom_library_ui` et `test_emulator_settings_ui` : bibliothèque déjà importée, aucune sélection automatique de sauvegarde, erreurs visibles, réessai explicite, commandes natives confirmées, travail hors du thread Qt et fermeture différée tant qu’un travail existe |
| Orchestration autoload (`test_autolua_flow`) | `test_native_launch_flow`, `test_run_ui_edges`, `test_integrated_game_workspace` et tests du contrôleur : références enregistrées avant préparation native, identité exacte de session, refus des réponses obsolètes, marqueur d’arrêt, contrôle de partie revérifié, refus du double lancement, échec sans mutation ni arrêt forcé |
| Dialogues de création immédiate (`NewRunDialog`, `RunChallengeDialog`) | `test_run_flow`, `test_runs_navigation`, `test_run_isolation_ui` : nouvelle page asynchrone, création sans activation ni lancement, modèles copiés et progression historique indépendante, demande « Jouer » explicite, guards d’identifiant, annulation et source d’import intacte |

Les tests de suppression bornée, conversion, backups/restauration, premier fichier de sauvegarde, déplacements d’installations, bibliothèque, exclusions de distribution et compatibilité Gen IV sont conservés. Les tests de mise à jour du composant couvrent aussi la préservation de l’ancien moteur, les données de jeu, les préférences, le refus d’un processus vivant et le rollback.

Le lot backend a exécuté **315 tests réussis** avant les dernières extensions sur la suppression d’un composant archivé et la préparation des chemins longs. Les résultats supplémentaires et ceux de la suite complète doivent figurer dans le rapport final de livraison ; ce chiffre n’est pas un résultat global de la refonte.

Toutes les données utilisées par ce lot sont synthétiques dans des racines temporaires explicites. Aucun essai de ce lot n’a modifié les jeux ou données personnelles.

## Vérification complémentaire — 13 novembre 2026

Les modules UI inactifs `setup_dialog.py`, `controls_page.py` et `graphics_page.py` ont été supprimés physiquement après vérification de l’absence d’import dans l’application. Les deux anciens assistants d’installation sont consolidés dans les tests du démarrage, des paramètres et de la bibliothèque. Les cas exclusivement consacrés aux DLL Lua, au choix d’un exécutable DeSmuME ou à l’édition de son INI disparaissent avec leurs fonctionnalités ; les protections sur les fichiers et les opérations asynchrones sont reprises dans les parcours actifs.

Le champ historique `script_version`, la valeur de format `emulator: desmume` et la clé de provenance `validation.lua: not_tested` restent décodables. Ils ne démarrent aucun programme et ne déclarent pas un suivi Lua actif. Les messages du validateur de protocole décrivent maintenant le format d’observation commun. Les parties Gen IV conservent uniquement l’identité de cartouche et le signal de présence ; l’injection d’un profil mémoire Gen V reste refusée.

Le contrôle groupé du 13 novembre a réussi : **302 tests, 77,07 secondes**. Il réunit les quatre suites de parcours de parties, le démarrage, les paramètres, le lancement natif, Gen IV, les formats de protocole/identité/formes et la préparation des ROM. Son journal local est `runtime/interface-refactor-20261105/backend-ui-protocol-20261113.txt` à la racine du dépôt. Ce résultat ciblé ne remplace pas la validation globale de livraison.
