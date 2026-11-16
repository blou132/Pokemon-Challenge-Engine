# Refonte de l'interface et moteur melonDS unique — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Livrer une application Windows avec cinq rubriques, une création intégrée, des challenges réutilisables et les deux écrans melonDS réellement affichés dans PCE.

**Architecture:** Garder les services de bibliothèque, progression, transformation et protection des parties. Remplacer les parcours historiques et retirer les lanceurs DeSmuME. Le moteur melonDS reste un processus natif isolé : un transport mémoire partagé borné fournit les images à un widget PySide6 et reçoit les entrées clavier/tactiles, sans reparentage de fenêtre.

**Tech Stack:** Python 3.14 / PySide6, melonDS C++ Qt/SDL, IPC Windows, pytest, PyInstaller.

**Spec:** `../specs/2026-11-05-interface-refactor-design.md` (demande utilisateur intégrale).

## Global Constraints

- Branche `feat/melonds-integration`, référence `124393007419590888df3238d94372ca05efb653`, aucune fusion dans `main`.
- Bibliothèque `%LOCALAPPDATA%\Pokemon-Challenge-Engine\library` inchangée ; neuf sources et neuf maîtresses protégées.
- Une copie indépendante par aventure, contrôlée avant transformation. Ne supprimer aucune donnée utilisateur.
- Gen IV classique uniquement ; aucun décodage mémoire Gen V appliqué à Gen IV.
- Garder les modèles, parties, sauvegardes, états et backups existants ; migration des formats compatibles seulement.
- ZIP public et Git sans ROM ni données personnelles. Sources et notices des composants redistribués incluses.
- La demande autorise directement les modifications, tests et livraison. Exécution dans le checkout de développement désigné, déjà propre ; pas de nouvelle demande d'autorisation pour ces opérations.

## Review Focus

- Jeu choisi à l'accueil immuable, y compris avec un modèle incompatible ou une actualisation de la détection.
- Fermeture, perte de focus ou panne du transport vidéo : aucune touche ne reste enfoncée ; état et sauvegarde conservés.
- Ancienne partie DeSmuME : migration sans besoin de son exécutable et sans écriture dans ses anciens fichiers.
- Petit écran et textes longs : navigation, boutons de fin d'étape et contrôles restent accessibles avec défilement.
- Bibliothèque absente ou altérée : pas de faux état prêt, ni fallback silencieux vers une ROM différente.

### Task 1: Navigation, accueil et création intégrée

**Files:** `app/ui/main_window.py`, `home_page.py`, `runs_page.py`, nouveau `new_run_page.py`, `widgets/responsive_grid.py`; tests de navigation et création.

**Interfaces:** MainWindow garde les identifiants internes existants 0 accueil, 1 éditeur, 2 règles, 3 challenges, 4 paramètres, 6 parties. Sidebar visible dans l'ordre Accueil / Mes parties / Challenges / Règles / Paramètres. `NewRunPage.configure(game_id, profiles, launch_profiles, profile=None)` ; `create_requested(dict)` ; `back_requested()` ; `selection()` valide le jeu fixe et le modèle.

- [x] Ajouter et exécuter des tests de création au jeu fixe, sans sauvegarde héritée et sans lancement automatique.
- [x] Remplacer le dialogue historique par une page à configuration et nom ; la copie est préparée en tâche de fond avant l'action Jouer.
- [x] Regrouper les neuf cartes d'accueil par génération, adapter le nombre de colonnes, simplifier Mes parties et son résumé de disponibilité.
- [x] Vérifier navigation/création/parties et conserver les tests de suppression, backups et reprise.

### Task 2: Challenges réutilisables

**Files:** `app/ui/challenge_page.py`, `profile_page.py`, composants d'étapes, `app/core/profile_manager.py`, tests associés.

**Interfaces:** Signaux `saved`, `back_requested`, `start_run_requested`, `open_requested` conservés ; `load_profile(profile)` distingue édition et duplication. Les fichiers profils existants restent lisibles.

- [x] Tester édition conservant l'identité/progression, duplication indépendante, suppression bornée, compatibilité et options conservées.
- [x] Construire les étapes jeu, règles, options, résumé et sauvegarde avec cartes contextuelles.
- [x] Déplacer les chemins d'outils vers les paramètres avancés ; conserver seed, modes Monotype et toutes les catégories Randomizer/Shiny.
- [x] Exécuter les tests éditeur, profils, transformations et dépendances.

### Task 3: Backend melonDS seul et migration

**Files:** `app/services`, `app/bridge`, ressources Lua historiques, outils/packaging, tests services.

**Interfaces:** Conserver les rapports setup/health et les façades de protection des parties. `BridgeController.start` et `GameModeService.launch` servent uniquement melonDS. `RunLaunchService` sait préparer ou migrer une ancienne partie sans exécutable DeSmuME.

- [x] Tester bibliothèque vide/altérée, moteur unique et migration d'anciens fichiers sans les modifier.
- [x] Retirer le fallback RetroBat, autoload et ressources Lua, anciens lanceurs et dépendances exclusives ; extraire les seuls parseurs de compatibilité nécessaires.
- [x] Adapter les vérifications de distribution, scripts, documentation active et tests historiques encore utiles.
- [x] Exécuter les tests bibliothèque, isolation, migration, sauvegardes, protocoles et transformations.

### Task 4: Transport natif et affichage du jeu

**Files:** patch/source native melonDS et outils de build, `app/services/melonds_display.py`, `app/ui/melonds_display_widget.py`, tests natifs/Qt.

**Interfaces:** `MelonDSDisplayWidget.bind(session_dir, session_id, pid, rom_sha256)`, `close_session()`, `release_inputs()`, `set_layout(vertical|horizontal|auto)`, `set_key_mapping(dict[str,int])`, signal `availability_changed(bool,str)`. Activation native explicite `PCE_EMBEDDED=1` ; canaux mémoire vidéo/entrées bornés et liés à l'identité de session. Lease des entrées 300 ms.

- [x] Tester dimensions/identité/tailles invalides, expiration des entrées, coordonnées tactiles et perte de focus.
- [x] Publier le framebuffer natif et consommer les entrées ; garder audio et manette SDL, sans fenêtre de jeu externe en mode intégré.
- [x] Dessiner les deux écrans dans le widget PCE en conservant leurs proportions ; documenter le rendu logiciel initial.
- [x] Compiler, tester, assembler le composant vérifié avec ses sources/notices et actualiser l'empreinte de confiance.

### Task 5: Écran de jeu intégré et paramètres

**Files:** `game_mode_window.py`, `game_mode_page.py`, `settings_page.py`, `rom_library_panel.py`, `rules_page.py`, tests UI.

**Interfaces:** Le coordinateur de session reste lié à la partie demandée et au contrôleur de progression. L'affichage se trouve dans la pile de navigation principale ; le retour ferme proprement la session avant de libérer ses ressources. Réglages natifs via `MelonDSCommands`, aucune simulation de vitesse/états.

- [x] Tester ouverture depuis Jouer/Reprendre, retour/fermeture, jeu demandé vs partie active, panneaux selon règles.
- [x] Remplacer le centre vide et supprimer les pipelines Lua/UI historiques ; commandes à gauche, progression contextuelle à droite.
- [x] Organiser Paramètres en bibliothèque / melonDS / données / avancés ; bibliothèque en cartes avec détails repliables et dates de contrôle.
- [x] Remplacer le sélecteur de jeu du catalogue par les huit catégories demandées et garder les limites dans les détails.
- [x] Vérifier les captures de chaque page à 1060×640, 1366×768 et 1920×1080.

### Task 6: Validation, audit et livraison

**Files:** scripts de validation privés sous `runtime`, rapport sous `docs`, packaging Windows.

- [x] Auditer toutes les références anciennes et effectuer une revue indépendante des changements et des invariants de stockage.
- [x] Exécuter les tests ciblés puis la suite pytest complète ; documenter les remplacements de tests obsolètes.
- [x] Tester les neuf jeux, les commandes, le tactile, le son, les états et reprise ; mesurer toute performance éventuellement annoncée.
- [ ] Vérifier avant/après les SHA-256 sources/maîtresses et préserver les aventures existantes.
- [ ] Reconstruire EXE et ZIP, contrôler contenu/licences/sources, tester l'EXE extrait hors dépôt et la découverte automatique des neuf jeux.
- [ ] Écrire le rapport honnête, committer et pousser uniquement la branche de développement.
