# Vérification V0.5 en développement et historique

Les essais d’intégration melonDS et Windows des 20–22 octobre sont suivis dans
le [rapport V0.5 melonDS](v0.5-melonds-validation.md). Les résultats ci-dessous
restent des preuves historiques avec leur propre périmètre.

## Poursuite V0.5 — du 16 au 19 octobre 2026

Branche `feat/v0.5-challenge-observation`, reprise depuis `18ac17e`.
Les résultats historiques ci-dessous restent conservés avec leur périmètre.

### Relance complète de référence

La suite de `18ac17edd01b74db60964c540eb900e7106f18a9`, après la correction
historique déjà présente dans ce commit, a été relancée dans un checkout séparé.
Résultat : **2 376 réussis, aucun échec, aucune erreur, aucun ignoré**, en
**1 421,539 secondes**. La commande utilise le Python du projet, depuis le dossier
de l'application :

```powershell
$env:PCE_LUA51_DLL = '<DLL Lua 5.1 locale vérifiée>'
python -m pytest -q --junitxml=runtime/v05-reference-full-with-lua.xml
```

Le rapport local est conservé sous
`runtime/v05-reference-tests/pokemon-challenge-engine/runtime/v05-reference-full-with-lua.xml`
à la racine du dépôt. La DLL reste locale et n'est pas redistribuée.

Deux tentatives antérieures restent des échecs exécutés, pas des validations :

- 2 375 réussis et un délai dépassé dans l'activation d'une fenêtre ; le cas seul,
  puis les deux fichiers concernés (34 tests), ont réussi sans modification.
- 1 941 réussis, trois délais dépassés, une erreur de fermeture et 432 ignorés.
  Les tests Lua ne trouvaient pas la DLL dans le checkout séparé. La variable
  explicite rétablit leur exécution ; les trois cas en échec passent nommément
  dans la relance complète ci-dessus. Aucun test n'a été supprimé ou désactivé.

### Changements et non-régression après la référence

- `e299856` : recherche bornée dans les sous-dossiers RetroBat, invalidation
  du cache lors de l'apparition d'une ROM, liens/jonctions exclus.
- `cabba77` : détection des outils locaux Randomizer ; validation d'un vrai JDK
  avec compilateur, conservation des chemins saisis et absence de téléchargement.
- `572812e` : déclaration, correction et retrait de l'individu Starter Only/Solo
  Run, identité forte, historique par partie et comparaison de présence.
  Les tests couvrent aussi les clones, identités faibles, formulaires périmés,
  évolutions documentées et limites de stockage. Aucun test historique modifié.

La suite complète de ce lot, exécutée avec la DLL Lua locale explicitement
configurée, donne **2 457 réussis, aucun échec, un ignoré**, en **774,78 secondes** :
`python -m pytest -q --tb=short --durations=10 --junitxml=runtime/v05-validation/tests-20261016-full.xml`.
Le seul ignoré est la création réelle d'un lien symbolique, refusée par Windows
avec `WinError 1314` ; les tests simulant le refus de liens/jonctions ont été exécutés.
Le ciblage préalable de désignation/observation/suivi donne 190 réussis en 26,80 s.
Compilation Python, audit du dépôt et `git diff --check` réussis.
Aucun build PyInstaller ni ZIP n'a été produit pour ce lot.

### Conditions d'évolution des ROM dérivées

`247b78f` ajoute un champ facultatif au rapport et sa consultation depuis les
règles de la partie, avec vérification de provenance au clic. Les anciens rapports
restent acceptés et affichent les conditions manquantes comme inconnues.
Après intégration avec Starter/Solo : **122 tests ciblés réussis en 24,66 s**
(transformation, dialogue des évolutions, désignation, règles Randomizer, isolation).

L'adaptateur Java a été compilé puis exécuté avec le JDK local 21 sur une copie
neuve de Blanc FR0 : 667 lignes et 320 conditions, ROM de sortie identique à la
référence `e2327f0c154919b0aee1c7467684e9fa551730afe30809a0af18043a2e7317a0`,
source inchangée selon hash, taille et signature de fichier. Les starters exportés
indiquent 246 → 375 (niveau 30), 418 → 606 (niveau 26), aucune évolution exposée
pour 632. Cela ne prouve pas leur déclenchement dans le jeu.
Preuve locale : `runtime/evolution-conditions-worktree/runtime/evolution-conditions-verification.json`.
Trois anciens rapports et ce nouveau rapport ont aussi été relus avec le nouveau
validateur, sans modification de leurs empreintes.

Suite complète finale du 19 octobre, incluant ce lot : **2 470 réussis, aucun
échec ni erreur, un ignoré**, en **1 052,60 secondes**. Commande :
`python -m pytest -q --tb=short --durations=10 --junitxml=runtime/v05-validation/tests-20261019-full.xml`,
avec la même DLL Lua locale. Le seul ignoré reste le test de lien symbolique
refusé par Windows (`WinError 1314`). Compilation Python et audit du dépôt
réussis ; 138 liens locaux des documents vérifiés, aucune cible absente.

### Retour de jeu réel fourni par l'utilisateur

Le 16 octobre, l'utilisateur confirme sur **Pokémon Blanc avec DeSmuME** :

- starters modifiés ;
- équipes de dresseurs randomisées, dont Bianca ;
- Pokémon sauvages randomisés sur les routes.

Il signale avoir corrigé un problème de commandes lié à Lua, sans fournir de
diff permettant d'attribuer cette correction au lecteur de production.
Le harnais local de validation injectait des boutons ; il est distinct des
scripts Lua distribués, qui n'utilisent pas `joypad.set`. Son injection est
désormais limitée à une commande explicite, avec relâchement, puis rend la main
aux commandes normales. Ce changement de harnais n'est pas un correctif produit.

L'utilisateur précise **ne pas avoir sauvegardé**. La reprise de progression,
les évolutions, les objets et les autres modes restent à tester. Aucun UUID,
seed, relevé d'équipe Lua ou contrôle de types n'est déduit de ce seul retour.
Un combat joué ne valide pas automatiquement un lecteur mémoire de combat.

### Sauvegarde et reprise réelles — 19 octobre

La partie de test `V05 White Randomizer real`, créée par les dialogues Qt PCE le
16 octobre, utilise la seed 5122026, les huit catégories et la ROM dérivée dont
l'empreinte figure ci-dessus. Les entrées de test sont envoyées par QTest dans
PCE et par boutons Lua dans DeSmuME ; aucune donnée Pokémon n'est simulée et
aucune écriture RAM n'est ajoutée. Ce n'est pas un parcours intégral à la souris.

À la reprise du travail le 19 octobre, cette aventure contenait une progression
datée du 18 octobre. Son acquisition pendant l'interruption n'est pas attribuée
au harnais. Un backup du DSV a été créé par le bouton PCE avant le nouvel essai.

| Contrôle réellement exécuté | Résultat |
| --- | --- |
| Identité et autoload | `IRAF / FR / 0`, `white_fr_rev0`, Lua 0.5.0, nouvelle session à chaque lancement |
| Équipe comparée au jeu et à PCE | Un Embrylex (246), N5, PV20/20, forme 0 ; identité forte conservée |
| Type modifié | **Combat** dans le résumé du jeu, `fighting` dans le rapport lié à la ROM |
| Règles affichées | Level Cap20 conforme pour cette observation ; présence non conforme à Monotype Spectre et Shiny Only, sans conclusion sur l'usage en combat |
| Sauvegarde Pokémon | Menu **Sauver**, confirmation et message de fin affiché ; DSV propre de 524410 octets mis à jour le 19 octobre |
| Fermeture et réouverture | Fermetures normales de DeSmuME puis PCE ; **Reprendre → Jouer** sur le même UUID, autoload et retour visible sur Route 1 |
| Persistance | Même équipe, même identité, même zone et snapshot de règles ; nouvelles données Lua dans une nouvelle session ; ROM et DSV inchangés par la reprise |

Les huit originaux surveillés (deux ROM, deux DSV, DeSmuME, son INI et deux DLL)
conservent empreintes, tailles et dates. Le backup préalable est conservé dans
l'espace de cette seule partie. Aucun save state n'a été utilisé pour la reprise.

Preuves locales exclues de Git : `runtime/v05u3/oct19-before-reopen.json`,
`oct19-reopen-verification.json`, `oct19saved.png`, `oct19resumed.png`,
`oct19typesverified.png`, `oct19rules.png` et `final.json` dans ce même dossier.
Ces preuves ne valident ni une évolution, ni un objet ramassé/utilisé, ni un taux
shiny personnalisé, ni une nouvelle lecture mémoire de combat. Starter/Solo reste
testé sur observations synthétiques, sans désignation réelle effectuée ici.

### Extension structurelle à Noir 2 — 19 octobre

Le service de transformation et l'adaptateur final ont réellement exécuté ZX
sur une copie neuve de Noir 2 FR0 (`IREF`), seed 5122026, huit catégories et
puissance similaire. La source conserve son hash et sa signature ; aucun DSV
n'est utilisé. Les huit catégories changent, 673 lignes et 320 conditions sont
relues. Starters exportés : 212, 590, 134. Dérivée : 288064060 octets, SHA-256
`f51e8544ba81364294205cec6f59281a97d5e6b2b069e8195e1f543a011a6b3d`.
Preuve locale : `runtime/v05-black2-transform-20261019-verification.json`.
**Aucun lancement de cette ROM dans DeSmuME ni lecture Lua n'est effectué par
cet essai.** Noir et Blanc 2 ne sont pas testés réellement dans ce lot.

## Premiers lots V0.5 — essais des 13 et 14 octobre, finalisation le 15 octobre 2026

Branche `feat/v0.5-challenge-observation`, base `40dc841`, sans fusion dans `main`.
Windows, Python 3.13.7, PySide6 6.11.2, pytest 9.1.1. Le moteur commun couvre
explicitement les quinze règles ; leur niveau effectif est décrit dans
[gen5-rule-observation.md](gen5-rule-observation.md). Cela ne signifie pas que les
quinze modes sont intégralement observables ou imposés dans le jeu.

### Bilan des tests exécutés

La collecte compte **2 376 tests**, contre 1 829 dans la base V0.4.1. Les 69
fichiers de tests historiques sont conservés ; douze fichiers ont été ajoutés.

| Commande depuis le dossier de l'application | Résultat |
| --- | --- |
| `python -m pytest -q --tb=short --durations=10 --junitxml=runtime/v05-validation/tests-final.xml` | Suite complète : **2 375 réussis, 1 échec, aucun ignoré**, en 983,62 secondes |
| Cas paramétré `test_death_tracking_notice_matches_actual_rules_without_manual_capture_or_badges`, avant correction de son attente | Reproduction ciblée : 3 réussis, 1 échec sur Mort permanente seule |
| `python -m pytest -q tests/test_manual_event_menu.py tests/test_rule_observation.py tests/test_rule_observation_ui.py --tb=short` | Après correction de l'attente : **101 réussis, aucun échec ni ignoré**, en 15,73 secondes |
| `python -m tools.audit_repository` | Exclusions vérifiées, aucun fichier local interdit ni format de secret usuel détecté |
| `git diff --check` et contrôle des liens locaux des sept documents concernés | Réussis |

L'unique échec complet venait d'une attente historique exigeant encore Nuzlocke
pour activer Mort permanente. La règle fonctionne désormais seule : le test
conserve ses quatre combinaisons et vérifie la présence de `permanent_death`,
au lieu du nombre de règles. Aucun comportement produit n'a été changé pour
masquer cet échec. Le passage ciblé couvre aussi les observations insuffisantes,
les confirmations manuelles et l'affichage. La suite complète n'a pas été relancée
après cette seule correction de test ; son résultat initial reste consigné tel quel.
Les autres tests ciblés des lots et les essais réels ci-dessous sont distincts.

### Sources et tests synthétiques

- Tables BW/B2W2 séparées, 649 espèces, 727/733 formes documentées, ressources
  PKHeX épinglées et régénération exacte après contrôle SHA-256.
- Lua 0.5.0 : lecture facultative de la forme, protocole v2 compatible avec les
  anciens scripts ; tests des permutations, états inconnus et mauvais profils.
- Shiny PID/OT, Monotype, plafond de niveau, stades, évolutions, historique,
  rechargement, déclarations manuelles et absence de fausses déductions de capture
  ou de soin. Mort permanente utilisable seule, avec les garde-fous d'identité.
- Randomizer : API Java à seed explicite, vérification des catégories relues,
  outils épinglés, publications exclusives, sources inchangées, refus des imports,
  provenance altérée et association au mauvais jeu/UUID ; provider des données
  effectives et refus d'utiliser aveuglément les types d'origine.
- UI : paramètres et outils regroupés dans le challenge, confirmation de ROM
  dédiée, sauvegarde importée refusée, anciens modèles conservés sans patch
  implicite, lancement direct historique redirigé vers une partie indépendante.

Ces tests emploient aussi des observations et outils synthétiques. Leurs résultats
ne prouvent ni rencontre shiny, ni combat, ni capture réelle.

### Compilation et interface Windows

- `python -m compileall -q app tools` : compilation Python réussie.
- Adaptateur Java compilé, puis réellement exécuté sur les copies Blanc décrites
  ci-dessous ; aucune installation système ajoutée.
- `python -m tools.verify_ui --entrypoint` : fenêtre Windows réelle affichée,
  boucle Qt exécutée puis fermeture normale, avec données de test isolées.
- Éditeur Randomizer à 1000 × 700 et fiche des règles rendus par Qt et relus
  visuellement : pas de défilement horizontal dans l'éditeur. Captures locales
  `pokemon-challenge-engine/runtime/v05-validation/randomizer-editor.png` et
  `observed-rules.png`, exclues de Git.
- Aucun exécutable PyInstaller ni ZIP portable construit pour ces lots.

### Essais réels distincts

| Essai | Résultat et portée |
| --- | --- |
| Blanc FR rev0 original, copie de ROM et import explicite d'un DSV | Deux lancements avec autoload Lua, formes 0 lues, trois individus classés normaux ; types et niveaux comparés aux règles ; relecture des résultats après fermeture |
| Équipe réellement lue | 511 N20 PV53/53, 535 N16 PV44/44, 499 N23 PV79/79 ; Monotype Feu souple : deux écarts ; plafond20 : dépassement du N23 ; Unevolved : 499 non conforme |
| ZX sur Blanc FR rev0, huit catégories, seed5122026 | Deux transformations indépendantes identiques bit à bit ; troisième transformation via isolation PCE donnant la même empreinte de ROM |
| ZX sauvages uniquement | Seule cette catégorie change parmi les huit structures comparées |
| ROM Randomizer isolée, nouvelle aventure sans import | ROM liée au nouvel UUID, provenance relue, 667 couples espèce/forme extraits ; lancement et réouverture DeSmuME avec IRAF/FR/rev0 et heartbeat Lua, fermetures normales |
| Écriture émulateur dans cette copie Randomizer | DSV de 524410 octets créé par DeSmuME ; slot réel et backup dans le dossier propre. Aucun dresseur sauvegardé ni progression reprise démontrés |
| Sources RetroBat avant/après les essais émulateur | Huit fichiers surveillés : SHA-256, tailles et dates inchangés ; aucune écriture RAM |

ROM Randomizer produite : 201424956 octets, SHA-256
`e2327f0c154919b0aee1c7467684e9fa551730afe30809a0af18043a2e7317a0`.
L'adaptateur final enrichit le rapport d'`identity_evolutions` sans changer cette
ROM. Les manifestes de transformation conservent leur état de validation initial
`emulator: not_tested` : les essais postérieurs sont consignés ici séparément,
sans réécrire leur provenance immuable.

Preuves locales exclues de Git : `runtime/iso12/v05a1/report.json`,
`runtime/iso12/v05b2/report.json`, `runtime/v05-randomizer-real/verification.json`
à la racine du dépôt. Le premier essai de harnais `v05b1` a échoué avant toute
transformation parce que son dossier de configuration n'existait pas ; il n'est
pas compté comme validation. Les essais réussis utilisent les services PCE et
un harnais Lua de boutons/slot, pas un parcours souris intégral de l'interface.

### Non validé et lots suivants

- ROM dérivée : sélection effective du starter, rencontre sauvage, combat,
  première sauvegarde du dresseur, reprise de cette progression et équipe Lua.
  Le heartbeat ne valide pas l'équipe ; aucune session de jeu suivie n'a été
  enregistrée pendant ces écrans de démarrage sans équipe.
- Shiny réel, formes alternatives, K.O./soin, évolution réelle et captures vers
  le PC : non validés par ces essais. Capture automatique, objets et causes de
  soin restent sans lecteur FR fiable ; aucune violation n'est inventée.
- Noir 2 : équipe toujours non validée réellement. Noir et Blanc 2 : aucun nouvel
  essai réel. **En attente de validation sur la machine utilisateur.**
- Taux shiny personnalisé : indisponible, aucun patch ROM FR compatible validé.
  Combinaisons nécessitant ces taux refusées ; conventions Nuzlocke + Shiny Only
  et Starter Only restent à définir avant de modifier les conflits du catalogue.
- Aucun build Windows portable ni ZIP produit dans ces lots V0.5 ; la distribution
  portable reste un chantier distinct. Aucun tag de release créé.

## Finalisation des fichiers par aventure — 12 et 13 octobre 2026

Base : `9e4483d55e5d767e1611b1f9e2872ecbe25ff6cc`, branche
`feat/v0.4.1-run-flow-autolua`. Windows, Python 3.13.7, PySide6 6.11.2,
pytest 9.1.1. Les versions de l'application, du protocole et du stockage sont
conservées. Les [sources DeSmuME](run-isolation.md) expliquent les choix de
chemins ; elles ne constituent pas une validation du jeu.

### Essais réels du 12 octobre

Les services de production PCE ont préparé puis lancé de vraies copies locales
avec DeSmuME et l'autoload Lua. Un harnais appelle ces services, actionne des
boutons via Lua et demande un slot au vrai émulateur. Aucune donnée d'équipe
n'est simulée et aucune écriture RAM n'est introduite. Il ne s'agit pas d'un
parcours intégral effectué à la souris dans l'interface PCE.

| Essai | Résultat observé |
| --- | --- |
| Blanc Classique A et Nuzlocke B, chacun avec import explicite d'une copie du DSV | ROM, exécutable/INI, DSV, slots et backups distincts sous leurs UUID ; empreintes des copies vérifiées |
| Premier lancement puis reprise de A et B | IRAF / FR / rev0 et `white_fr_rev0` ; équipe de trois lue à chaque session ; deux sessions et environ 18 secondes suivies séparément pour chaque partie |
| Équipe Blanc réellement reçue | Espèce 511, niveau 20, PV 53/53 ; espèce 535, niveau 16, PV 44/44 ; espèce 499, niveau 23, PV 79/79 |
| Isolation pendant les sessions | Empreintes, tailles et dates des fichiers des autres parties inchangées ; slots `.ds0` produits par DeSmuME et backups PCE dans les dossiers propres |
| Suppression de la partie de test A | Inventaire vérifié puis suppression effective ; tous les fichiers vérifiés de B et de Noir 2 conservés identiques |
| Blanc, nouvelle aventure sans import | DSV absent avant lancement puis créé par DeSmuME, distinct de la sauvegarde importée ; pas de faux DSV fabriqué par PCE |
| Noir 2 après fermeture de Blanc | IREF / FR / rev0 et `black2_fr_rev0`, autoload et 185 messages réels, slot propre créé ; équipe non lue |
| Noir 2 neuf, puis essai séparé avec import | Respectivement 164 et 139 messages, environ 70 secondes par essai, slots réels, fermeture normale et arrêt Lua ; aucune équipe initialisée observée |
| Sources RetroBat | SHA-256, taille et date de modification identiques avant/après pour les deux ROM, les deux DSV, DeSmuME, son INI et les deux DLL Lua |

La capture Noir 2 neuf montre **Nouvelle partie** ; l'essai importé a atteint
l'introduction avec Keteleeria. Le DSV importé avait été copié à l'identique.
Cela ne suffit ni à conclure que cette sauvegarde est invalide, ni à valider la
lecture de l'équipe de Noir 2. Aucun offset n'a été modifié pour contourner cette
limite. La création d'un DSV prouve une écriture de l'émulateur, pas l'achèvement
d'une nouvelle aventure ni une sauvegarde manuelle du dresseur.

Le blocage par une ancienne session est reproduit par les tests d'orchestration :
la reprise était refusée tant que le processus précédent restait actif. Le
nouveau parcours propose une fermeture normale confirmée, attend sa fin puis
arrête Lua avant le nouvel UUID. Le lancement réel Blanc → Noir 2 est vérifié
par les services. La cause exacte de l'incident utilisateur initial, sans sa
trace, n'est pas certifiée rétrospectivement.

Preuves locales exclues de Git : `runtime/iso12/r2/report.json`,
`runtime/iso12/r4/report.json`, `runtime/iso12/r5/report.json` à la racine du
dépôt. Les essais antérieurs r1/r3 sont partiels : un arrêt précoce du harnais
Lua empêchait la lecture et le slot dans r3. Après correction du harnais de
boutons/captures, r4/r5 confirment la continuité des heartbeats. Ces échecs ne
sont pas comptés comme validations d'équipe.

### Tests automatisés et interface

Passe finale sur le code des commits `e56b314` et `c2513ae` : **1 829 tests
réussis, aucun échec ni ignoré**, 775,03 secondes. Les 1 716 cas historiques
sont conservés et 113 cas ajoutés dans cinq modules. Commande exécutée :

```powershell
..\.venv\Scripts\python.exe -m pytest -q --tb=short --durations=10 --junitxml=runtime/run-isolation-review/tests-final-delivery.xml
```

Les nouveaux cas utilisent des ROM, PE, DLL et sauvegardes synthétiques. Ils
couvrent les copies et leur empreinte, les imports, la reprise sans sources
RetroBat disponibles, les mauvaises identités, les liens/jonctions, les conflits
d'écriture, les suppressions interrompues et les inventaires périmés. Les tests
Qt couvrent le choix nouvelle aventure/import, la confirmation, le détachement
de l'autosave, le changement de session et le maintien des anciens profils.

Les premières passes ont révélé un accès à un profil historique `None`, deux
préconditions absentes dans des tests du changement de session et un délai
insuffisant du harnais Qt pour deux workers de suppression. L'accès a été
corrigé, les préconditions reproduisent la sélection réelle et le harnais cède
le GIL en attendant les opérations, sans retirer les assertions. Une passe
complète intermédiaire a donné **1 803 réussites et deux échecs**, puis la passe
suivante **1 824 réussites, aucun échec ni ignoré**. Cette dernière a été
interrompue longuement par la session de travail ; sa durée n'est pas une mesure
de performance de l'application.

Les dernières régressions ont été reproduites avant correction : deux DLL
manquantes acceptées par la préparation, puis présence du premier DSV non
mémorisée à la fermeture sans backup. Les passes ciblées après correction ont
donné **63 réussites** (isolation et actions de fichiers) et **46 réussites**
(premier DSV/backups et service Mode Jeu). Les sources synthétiques restent
identiques et une reprise refuse la disparition d'une sauvegarde déjà constatée.

`compileall -q app tools` réussit. `tools.verify_ui --entrypoint` a réellement
affiché puis fermé la fenêtre Windows avec une base isolée, code 0. Le rendu Qt
de création à 700×700 a été inspecté. L'audit Git après indexation vérifie les
exclusions et ne détecte aucun fichier interdit ni format de secret usuel ;
`git diff --check` et les liens documentaires locaux sont valides. Aucun build
PyInstaller n'a été exécuté pour cette phase Python.

### Limites conservées

- Noir, Noir 2 et Blanc 2 : lecture réelle d'équipe encore ouverte.
  **En attente de validation sur la machine utilisateur.**
- K.O. → mort virtuelle PCE → soin, évolutions et captures automatiques : les
  validations réelles antérieurement ouvertes le restent. Aucun challenge n'est
  imposé dans Pokémon.
- Le parcours complet des nouvelles confirmations par clic utilisateur n'est
  pas validé en jeu ; les widgets et workers sont testés avec données synthétiques.
- Une fermeture forcée de PCE avant qu'il observe le premier DSV n'offre pas la
  même détection de disparition qu'une fermeture normalement suivie.
- Isolation validée sur le build DeSmuME reconnu. Chaque aventure consomme une
  copie complète de la ROM et de l'émulateur. Les états manuels renommés restent
  à associer explicitement.
- Packaging V0.4.2 différé par la nouvelle priorité : aucun exécutable PyInstaller
  ni ZIP distribué ou validé. Aucune fusion dans `main`.

## Installation automatique et actions manuelles — 8 octobre 2026

Base : `ef93ce13bbfef5115180e4b86b1487fa5c45c9e0`, branche
`feat/v0.4.1-run-flow-autolua`. La séparation interne Profile/Run et les versions
de l'application, du protocole et du lecteur Lua sont conservées.
Environnement de vérification : Windows, Python 3.13.7, PySide6 6.11.2 et pytest 9.1.1.

La recherche bornée devient le parcours normal : démarrage sans assistant imposé,
états par jeu, préparation des ZIP simples et sauvegarde unique préremplie à la
création. Les choix manuels restent disponibles dans Avancé. Une partie existante
conserve ses références et son empreinte ; seuls les chemins manquants peuvent
être retrouvés, sans changer silencieusement de ROM ou de sauvegarde. Le choix de
ne lier aucune sauvegarde est également conservé. Les saisies du Mode Jeu sont
regroupées dans Actions manuelles, avec les conditions du suivi automatique des
morts indiquées séparément.

### Tests synthétiques et interface

Les nouveaux tests utilisent des en-têtes ROM, des exécutables PE, des DLL et des
sauvegardes synthétiques dans des dossiers temporaires. Les lecteurs système sont
remplacés par un lecteur temporaire borné ; aucun téléchargement ni lancement de
jeu n'est autorisé par ces fixtures.

| Cas demandés | Vérification exécutée |
| --- | --- |
| A, B, E, G | Vrais widgets MainWindow et vrais services : démarrage avec configuration vide, RetroBat synthétique, Blanc ZIP, exécutable et sauvegarde uniques ; préparation sans popup, originaux identiques et nouvelle Run persistée avec ses références |
| C | Bibliothèque vide : quatre états Jeu non trouvé, création accessible, aucun popup d'erreur globale |
| D, F | Émulateurs ou sauvegardes multiples : choix explicite ; absence de choix arbitraire et préparation après résolution |
| H | Chemins manuels, préférences, sauvegarde explicite et absence d'association conservés ; modification pendant une recherche puis échec d'écriture et nouvelle tentative |
| I | Source déplacée : récupération bornée d'une copie unique compatible avec l'empreinte ; refus des ambiguïtés et copies différentes |
| Avant Jouer | Vérification de la partie demandée, sauvegarde figée indépendante des candidats globaux et absence de blocage dû à un autre jeu |
| Interface | Champs avancés repliés, choix Lua consenti, menu Actions manuelles, navigation et timers réactifs pendant la recherche |

- **72 cas ajoutés** dans cinq modules : 23 pour la préparation automatique,
  13 pour le diagnostic/paramètres, 10 pour le démarrage complet, 13 pour la
  récupération d'une partie et 13 pour le menu manuel.
- Passe finale du démarrage : **10 tests réussis**, 48,17 s. Elle couvre aussi le
  contrôle périodique sans navigation, la reprise différée après arrêt de session
  et l'absence de nouveau worker pendant la fermeture.
- Passe UI ciblée : **92 tests réussis**, 24,89 s, dans
  `test_automatic_installation_ui`, `test_game_mode_ui`, `test_bridge_ui`,
  `test_runs_navigation` et `test_run_creation`.
- Suite complète finale : **1 716 tests réussis, aucun échec ni ignoré**, 691,99 s.
  Commande : `python -m pytest -q --durations=10 --junitxml=runtime/automatic-startup-review/tests-full-final.xml`.
  La suite inclut les 1 644 cas précédents et les 72 nouveaux cas.
- `compileall -q app tools` : réussi. `tools.verify_ui --entrypoint` : véritable
  fenêtre Windows affichée, recherche sur données isolées, fermeture propre,
  code 0. Aucun packaging exécutable effectué ; aucun build supplémentaire n'est
  configuré pour cette application Python.
- `tools.audit_repository` exécuté après indexation des nouveaux tests : exclusions
  Git vérifiées, aucun fichier local interdit suivi ni format de secret usuel
  détecté. `git diff --check` : réussi. ROM, sauvegardes, configurations et preuves
  locales restent exclus de Git ; aucune fusion dans `main`.
- Rendus Qt relus : bibliothèque à 1280×700 et 1060×640, paramètres, création à
  700×610, diagnostic à 980×720 et 760×560, page Mode Jeu et menu manuel. Les polices
  Segoe UI sont chargées pour les rendus hors écran. Artefacts locaux ignorés :
  `runtime/automatic-startup-review/`, `runtime/automatic-ui-review/` et
  `runtime/manual-events-*.png`.

Une première passe complète a donné **1 712 réussites et un échec** : le délai du
nouveau test de deux recherches successives expirait pendant les vérifications
de chemins. La pile du worker montrait `local_path`/`is_junction`, sans échec de
persistance ni perte du choix ; la deuxième recherche avait commencé. Le harnais
cède désormais davantage le GIL et attend les deux opérations avec un délai
adapté. Les assertions sur le nombre de recherches, la réactivité, les chemins
persistés et l'absence de relance en boucle sont conservées. Ce cas passe dans la
passe ciblée finale. Le premier test de création a aussi été corrigé pour comparer
`Run.active_rules` à son type réel tuple, sans changer le modèle.

### Fichiers réellement installés — portée limitée

Avec une configuration vide et une base PCE isolée, les services de production
ont détecté **un RetroBat, un DeSmuME x64 et les DLL Lua vérifiées**. SHA256, taille
et date de modification de l'exécutable, de l'INI et des deux DLL sont identiques
avant et après. Aucun lancement d'émulateur, installation ou téléchargement n'a
été effectué. Préparation : 0,901 s ; appel suivant avec rapport en cache : 0,011 s.

Le parcours borné de `roms/nds` ne contenait **aucun fichier .nds ou .zip** à sa
racine, sans avertissement de lecture. Les quatre jeux ont donc correctement
gardé l'état Jeu non trouvé. Les sous-dossiers ne sont pas parcourus récursivement.
Rapport agrégé local ignoré : `runtime/automatic-real-files-e2d78972/report.json`.

L'extraction d'une ROM réelle, l'association d'une sauvegarde réelle, le lancement
de Blanc, le heartbeat et les lectures d'équipe dans ce nouveau parcours restent
**En attente de validation sur la machine utilisateur.** Les succès synthétiques
ne remplacent pas cet essai. Les validations réelles antérieures ci-dessous
conservent leur portée historique.

## Simplification Mes parties / Modèles de challenge — 7 octobre 2026

Base : `c7f8ecba578e1da5b3298de63ce3e06efbb94dc3`, branche
`feat/v0.4.1-run-flow-autolua`. Le changement porte sur la navigation et les
libellés. Les formats Profile/Run, règles figées, données personnelles et versions
restent inchangés ; aucune migration n'est exécutée.

### Tests synthétiques et interface

- Référence avant modification : **108 tests réussis** dans `test_ui_flow`,
  `test_runs_ui`, `test_run_creation` et `test_run_integration`.
- **14 nouveaux cas** : huit dans `test_runs_navigation.py`, six dans
  `test_model_manager_ui.py`. Ils couvrent l'entrée principale, les trois sources
  de création, les retours, les brouillons, l'annulation, la préselection du modèle,
  les règles consultables et figées, ainsi que l'accès à l'ancien suivi sans
  transférer sa progression dans une nouvelle partie.
- Passe ciblée finale : **139 tests réussis** dans ces deux nouveaux modules et
  `test_ui_flow`, `test_run_creation`, `test_run_integration`, `test_first_run_ui`,
  `test_game_mode_ui`, `test_bridge_ui`.
- Suite complète : **1 644 tests réussis, aucun échec, aucun ignoré** en 538,30 s.
  Commande : `python -m pytest -q --junitxml=runtime/ux-runs/tests-full.xml`
  avec l'environnement virtuel du dépôt et `QT_QPA_PLATFORM=offscreen`.
- **20 rendus Qt sur données synthétiques** : bibliothèque vide/remplie, modèles,
  ancien suivi, éditeur et trois sources de création, aux fenêtres de 1366×768 et
  1060×640 (dialogues de création : 700×610). Contrôle des textes et boutons avec
  les polices Segoe UI de Windows ; les actions sous le résumé des modèles sont
  accessibles par défilement. Artefacts locaux ignorés : `runtime/ux-runs/`.
- `compileall -q app tools` : réussi. Démarrage natif Windows via `app.main`
  sur données isolées : Mes parties visible, sélection correcte, fermeture propre,
  code 0. Ce contrôle remplace uniquement le déclenchement de l'assistant de
  première installation, couvert séparément par les tests.
- Aucun packaging exécutable effectué ; aucun outil de build supplémentaire
  n'est configuré dans ce projet Python.

La première passe ciblée a donné **132 réussites et sept échecs** : quatre
utilisaient par erreur une méthode de sérialisation absente de Profile dans les
nouveaux tests, un test mesurait l'Accueil sans le sélectionner après le changement
de page initiale, et deux mesures du Mode Jeu utilisaient Qt sans aucune police.
Ces causes ont été corrigées dans les tests. Sur le même composant Mode Jeu
inchangé, la largeur mesurée passe de 1393 à 1366 après chargement de la police
réelle. Le fixture concerné suit désormais la méthode de la suite de régression
visuelle existante ; les dimensions attendues et assertions sont conservées.
Un premier contrôle de démarrage s'est terminé par une erreur de nettoyage du
harnais : son journal temporaire était encore ouvert. Le harnais ferme maintenant
ses handlers avant nettoyage ; le second passage est réussi.

### Limites

Aucun lancement de ROM, entrée de jeu, accès à une sauvegarde Pokémon utilisateur
ou nouvelle validation réelle DeSmuME pour ce changement UX. Les validations
réelles V0.4.1 consignées ci-dessous restent des vérifications antérieures et ne
sont pas remplacées par les tests synthétiques de navigation.

## V0.4.1 — création, activation exacte et autoload Lua, 7 octobre 2026

Base exacte : `237614fe4269f1420e46c86c3de26758500b09f9`, dépôt propre sur
`feat/v0.4-runs-permadeath`, puis branche `feat/v0.4.1-run-flow-autolua`.
Aucune fusion dans `main`. Application **0.4.1**, lecteur Lua **0.4.0**,
protocole **2**, Run **schéma 1** et challenge **0.1.0**.

### État de référence et non-régression

Avant modification, la suite source a donné **1 510 réussites et un échec** :
`test_incomplete_identity_keeps_tracking_waiting_without_writes` a dépassé son
délai Qt de trois secondes. Les **20 tests du module concerné** ont ensuite
réussi sans modification. La compilation et le démarrage natif Windows ont réussi.
Ce résultat de référence n'est pas présenté comme une première exécution verte.

Résultat de la suite complète : **1 630 tests réussis, aucun échec, aucun ignoré**,
avec **1 511 cas historiques conservés et 119 nouveaux cas**. Rapport local
`runtime/v041-tests-final.xml`. Un complément de **81 tests ciblés**, tous réussis,
vérifie aussi le dernier ajustement du consentement dans les lancements configurés
sans AutoSetup. `compileall app tools` et le démarrage natif `app.main` sur données
isolées sont réussis après cet ajustement (fermeture propre, code 0).

Une première suite intermédiaire avait donné 1 610 réussites et un dépassement
du même délai de préparation Qt, dans un autre cas de `test_tracking_ui.py`.
Le helper de test cède désormais explicitement le GIL aux workers après le
traitement des événements Qt. Le délai maximal de trois secondes et les assertions
restent inchangés ; aucun test n'est désactivé. La suite complète ci-dessus a
ensuite réussi. Les attentes hors test et interruptions de session ne constituent
pas une mesure de performance de l'application.

Deux tests existants ont été adaptés
au lancement désormais asynchrone et à l'ordre Bridge avant processus ; leurs
vérifications de fond sont conservées. Les assertions du diagnostic sont enrichies
pour distinguer un jeu lançable d'un support Lua prêt. Aucun test n'a été supprimé pour faire
passer la suite.

| Nouveaux cas | Nombre |
| --- | ---: |
| Service d'autoload, consentement, INI et erreurs atomiques | 42 |
| Sources de création, éditeur existant et bibliothèque | 26 |
| Activation et navigation entre parties | 13 |
| Orchestration Jouer, heartbeat, timeout, reconnexion et contrôles | 19 |
| Verrouillage temporaire de l'accusé Windows | 10 |
| Disposition verticale du Mode Jeu avec partie et récupération Lua | 9 |

Les nouveaux tests couvrent les trois sources de création, snapshot indépendant,
filtres masquants, carte et compteur immédiats, A/B, restauration de sélection,
échecs atomiques de `active.json`, publications asynchrones périmées, ordre
bridge/autoload/processus, consentement, timeout, arrêt pendant préparation,
reconnexion, refus des anciennes sessions, sauvegarde/restauration INI et
verrouillage Windows temporaire de l'accusé Lua. Ce sont des **tests synthétiques**.

### Causes reproduites et correction du parcours

- La bibliothèque était déjà relue après création, mais ses filtres pouvaient
  masquer la nouvelle partie et l'ouverture du Mode Jeu recouvrait la page sans
  confirmation. La carte est maintenant relue, comptée, surlignée et rendue visible,
  avec « Partie créée » ; seuls les filtres qui la masqueraient sont réinitialisés.
- Une session A occupée pouvait refuser la reprise de B tout en conservant la
  fenêtre A. Le traitement d'activation ouvrait aussi cette ancienne fenêtre
  avant de lui associer B. L'intention de reprise est désormais mémorisée dès le
  clic, les signaux périmés sont ignorés et B est associée avant affichage.
  Une confirmation interne du worker précède l'écriture atomique de la sélection ;
  la publication finale et l'ouverture attendent son succès. Les identifiants
  demandé, contrôleur et `active.json` doivent correspondre, sinon les actions
  « Réessayer » et « Retour à Mes parties » sont proposées.
- Le lancement préparait auparavant Lua après avoir démarré DeSmuME. Il prépare
  maintenant la session, son `connect.lua` et l'autoload avant le processus.
- Les parties persistantes évitaient la lecture des contrôles dans `_game_changed`
  et `set_persistent_run` ne la remplaçait pas. La configuration de l'exécutable
  de la partie est relue à l'association, au changement d'environnement et à la
  réouverture. L'absence réelle de mapping propose « Configurer les contrôles ».

Le challenge direct réutilise `ChallengePage` et `ChallengeEngine`, garde
`profile_id = null` et fige toutes les règles et paramètres. Aucun nouveau moteur,
offset ou mécanisme d'application des règles n'est ajouté.

### Essai réel du bouton Jouer sur copies isolées

Rapport local : `runtime/v041/t04/report.json`, harnais `runtime/v041_verify.py`,
exclus de Git. Un dossier neuf contient les copies de l'EXE, des DLL vérifiées,
de Pokémon Blanc FR rev0 et d'une sauvegarde explicitement partagée entre A et B.
L'INI de départ a **AutoLoad=0** et un script personnel témoin conservé dans son
propre dossier Lua. Le harnais utilise les widgets Qt de PCE : formulaire de
création, bouton Jouer et bouton Activer du dialogue de consentement. Il n'envoie
aucune entrée au système ou au jeu et ne remplace aucun service de production.
Il ne prépare pas l'autoload à la place de l'application et n'ouvre pas Lua Scripting.

Build testé : DeSmuME x64 0.9.14 git#a779eb7, SHA-256
`34fe290e387722f1b4320751bf0b0f50844079833c7dce57c273d6b054becac0`.
Les sources du mécanisme officiel restent distinctes de cette preuve réelle,
dans [lua-runtime.md](legacy-removal-2026-11-06.md) et [desmume-bridge.md](legacy-removal-2026-11-06.md).

| Contrôle | Résultat réel du dernier essai |
| --- | --- |
| Création A puis B | Cartes présentes immédiatement ; compteurs 1/1 puis 2/2 ; confirmation et surlignage |
| Partie affichée | B avant son lancement ; A après reprise explicite, jamais A à la place de B |
| Jouer | Un seul clic pour B, puis un seul pour A ; aucun chargement manuel de script |
| Consentement | Un clic Activer lors de B ; choix réutilisé pour A, aucune seconde demande |
| Identité | `IRAF / FR / 0`, lecteur `0.4.0`, sessions Lua distinctes |
| Heartbeat | 34 messages pour B et 32 pour A au relevé ; interface « Lua · connecté » / « EN JEU » |
| Équipe | Feuillajou 511 N18, PV 48/48 ; Tritonde 535 N15, PV 42/42 ; Grotichon 499 N23, PV 79/79 |
| Durée et autosave | Plus de six secondes suivies dans chaque partie ; équipe enregistrée sur disque avant fermeture |
| Séparation A/B | A reste vide pendant le jeu de B ; statistiques de B inchangées pendant le jeu de A |
| Redémarrage PCE | Sélection B restaurée, puis reprise explicite de A |
| Contrôles | Mapping INI relu, touches disponibles dans les deux parties ; les entrées de jeu ne sont pas testées |
| Restauration | AutoLoad revient à 0 et Lua à son dossier précédent ; script personnel témoin inchangé |
| Intégrité | EXE/INI/DLL/ROM/save originaux inchangés par empreintes avant/après ; ROM et save copiées inchangées aussi |

Les premiers passages de ce harnais ont nécessité des corrections de vérification :
attente Qt qui ne cédait pas assez le GIL aux lectures de fichiers, attente de
l'enregistrement des références avant le clic Jouer, puis appel au lecteur INI
sans son argument de valeur par défaut. Ils ne sont pas comptés
comme des essais complets réussis. Le dernier passage se termine avec code 0.
Un verrou Windows ponctuel sur `ack.txt` observé dans le passage précédent a
motivé trois essais bornés de remplacement atomique (5 puis 10 ms d'attente),
avec propagation de toute erreur persistante ; les autres erreurs ne sont pas masquées.

### INI, repli manuel et limites

Après accord lié au chemin et à l'empreinte de l'exécutable, seuls
`[Scripting] AutoLoad=1` et `[PathSettings] Lua=<dossier PCE de cette session>`
sont configurés. Le loader porte le vrai nom `Path.stem` de la ROM préparée.
Un backup complet précède le remplacement atomique ; le journal local conserve
les anciennes lignes des deux clés. La restauration préserve les autres réglages
et refuse d'écraser une modification externe de ces clés. Aucun INI n'est édité
pendant l'exécution de DeSmuME. Désactiver l'option restaure les réglages avant le
prochain lancement manuel, émulateur fermé.

Build inconnu, support Lua non vérifié ou impossibilité d'autoload : repli manuel
explicite. Le jeu peut démarrer si ses autres références sont valides ; le support
Lua manquant doit être réparé pour obtenir des messages. Sans heartbeat au bout
de huit secondes, l'interface propose réessai, mode manuel et diagnostic sans
tuer DeSmuME. Reconnecter crée une nouvelle session et un nouveau loader ; dans
un processus déjà ouvert, l'exécution manuelle est nécessaire et l'INI reste intact.

Les neuf rendus Qt **Windows** inspectés couvrent les états attente/erreur/connecté,
1366×768 compact et standard, puis 1920×1080 standard. Le décor central s'adapte
sans chevauchement avec Jouer. Les grandes dimensions sont des widgets enfants
à taille exacte, pas la preuve d'un écran physique 1920. Preuves locales :
`runtime/v041-ui/review-geometry.json` et PNG associés, exclus de Git.

L'essai réel ne provoque ni variation de PV, K.O., soin après mort, capture,
combat ou changement de zone. Aucune zone nommée n'a été reçue ; aucune validation
réelle supplémentaire de ces lectures n'est revendiquée. Les autres jeux/builds,
longs chemins particuliers et configurations personnelles non testés restent
**En attente de validation sur la machine utilisateur.** Aucune écriture RAM,
aucune modification de ROM ou sauvegarde utilisateur, aucune commande de jeu.

## V0.4 — parties et mort permanente, 3 octobre 2026

Base exacte : `58395b4607cc38270dd68b8a31d5a0fd44a880ea`, branche source
`feat/v0.3.6-auto-setup`. Avant modification : dépôt propre, **1 167 tests réussis,
aucun ignoré** (218,50 s), compilation et point d'entrée Qt Windows réussis.
Travail sur `feat/v0.4-runs-permadeath`, sans fusion dans `main`.

Versions : application **0.4.0**, Lua **0.4.0**, Run **schéma 1**. Challenge
**0.1.0**, progression historique **2** et protocole **2** conservés.
Les champs PID/OTID et la capacité `party_identity` sont facultatifs ; les messages
historiques continuent d'être acceptés. Aucun offset absolu mémoire n'est ajouté.

### Tests synthétiques et interface

**Résultat complet : 1 511 tests réussis, aucun ignoré.** Les 1 167 cas historiques
sont conservés, avec 344 nouveaux cas. Deux assertions d'équipe Lua historiques
sont enrichies des deux champs d'identité, sans retirer les valeurs déjà vérifiées.
Le temps total affiché par pytest inclut une longue interruption de session et
ne constitue pas une mesure de performance. La compilation `app`/`tools` et le
point d'entrée natif `app.main` sont aussi vérifiés sur des données temporaires.
Après les derniers ajustements de l'affichage, **124 tests ciblés d'intégration
et d'interface** ont également réussi, ainsi qu'une nouvelle compilation et un
nouveau démarrage natif avec fermeture propre (code 0).

La suite couvre UUID, classique, copie figée du profil, écritures atomiques,
corruption préservée, modifications concurrentes, sessions, changements de jeu,
heartbeat, arrêt de DeSmuME, crash, debounce, erreurs disque et fermeture/reprise.
Les tests de mort couvrent transition PV, première observation zéro, règles
inactives, collisions, changement de slot/niveau/espèce, soin après mort,
confirmation manuelle et correction historisée. La table d'évolution couvre les
649 espèces ; branches sœurs, dévolution et création de Munja ne sont pas prises
pour une évolution du même individu.

Les essais Qt couvrent 0/1/20 parties, filtres, recherche, tris, six sections,
cimetière, confirmations, données inconnues et derniers backups. La revue a aussi
reproduit puis corrigé fermeture/réouverture du Mode Jeu, lancement historique
pendant une partie, réactivation administrative d'une archive, sauvegarde refusée
avant lancement et clics rapides sur les badges. Les références doivent être
durablement enregistrées avant le démarrage du processus.

Rendus inspectés avec le backend **Qt Windows** : bibliothèque à 1146×718 et
1700×1030 (surfaces prévues après sidebar/chrome pour fenêtres 1366/1920), création,
cimetière, équipe soignée toujours marquée morte, puis Mode Jeu à **1366×768** et
**1920×1080** exacts. Les grandes surfaces sont rendues comme widgets enfants à
taille fixe, le moniteur disponible bridant les fenêtres natives de cette taille.
Il s'agit de rendus de widgets, pas de captures prouvant un écran physique 1920.
Fichiers de revue locaux : `runtime/v04-ui/`, exclus de Git.

### Essai réel sur copie isolée de Pokémon Blanc FR rev0

Le harnais local `runtime/v040_verify.py`, non versionné, a créé un dossier neuf
avec copies de l'exécutable, ROM et `.dsv`, DLL Lua vérifiées et INI de test dont
toutes les sorties restent dans ce dossier. L'autoload Lua de cet INI sert au
harnais ; il ne prouve pas une activation automatique de Run dans l'interface produit.
Aucune entrée clavier/joypad, commande de combat, modification RAM ou chargement
de save state n'a été envoyé. Seul le processus créé par cet essai a été arrêté.

Services de production utilisés : AutoSetupService, RunLaunchService,
GameModeService, EmulatorService, BridgeService, RunManager et RunTrackingService.
Partie créée : **Blanc V0.4 Test**, règles Nuzlocke, Mort permanente, Species Clause.
Build DeSmuME x64 0.9.14 git#a779eb7, SHA-256 de l'exécutable
`34fe290e387722f1b4320751bf0b0f50844079833c7dce57c273d6b054becac0`.

Résultat du rapport local `runtime/v040/t01/report.json` :

| Contrôle | Résultat réel |
| --- | --- |
| Identité et heartbeat | Blanc `IRAF / FR / 0`, script `0.4.0`, 84 messages |
| Équipe | 2 Pokémon : Grotichon 499, niveau 19, PV 67/67 ; Feuillajou 511, niveau 17, PV 46/46 |
| Identité individuelle | Deux paires PID/OTID reçues et deux individus persistés ; pas de comparaison indépendante de leurs valeurs brutes |
| Partie et durée | Statut actif, 21,0877 s suivies avec processus vivant et messages valides |
| Autosave en session | Équipe présente sur disque avant fermeture, durée intermédiaire 17,1913 s |
| Réouverture | Même run, 21,0877 s conservées, aucune session active ni temps hors ligne ajouté |
| Zone nommée | Non reçue pendant cet essai sans interaction |
| Variation de PV, K.O., soin après mort | Non provoqués et non observés ; aucune validation réelle revendiquée |
| Intégrité | Empreintes ROM/save/EXE/INI/DLL originaux inchangées ; ROM de copie inchangée |

La relecture du fichier réel après renforcement de la validation du modèle a
également réussi sans le modifier. Le temps suivi est celui de la réception
éligible, pas le compteur interne du jeu ; les menus/pauses ne disposent pas d'un
drapeau fiable pour être déduits automatiquement.

### Validation utilisateur et limites

**En attente de validation sur la machine utilisateur.** Restent à parcourir dans
la V0.4 : zones nommées, variation de PV hors combat, K.O. après synchronisation
de fin de combat, mort virtuelle conservée après soin, évolution, plusieurs parties,
reconnexions, fermeture/reprise et crash en usage prolongé. Le constat utilisateur
V0.3.6 sur zones et PV reste une preuve distincte ; il ne remplace pas ces essais.
Les retours serviront aux corrections V0.4.1/V0.4.x.

Les captures et badges restent manuels. Aucun ajout à l'équipe n'est une preuve
de capture. Une ambiguïté PID/OT ne redevient pas fiable automatiquement. Une mort
manuelle sans individu stable reste au cimetière sans condamner arbitrairement un
membre de l'équipe. La règle est virtuelle : aucune suppression, déplacement PC,
interdiction de soin, écriture RAM ou patch ROM. Les anciens profils restent
intacts, sans migration forcée ni mise à zéro. `runs/`, ROM, sauvegardes, secrets,
configurations et journaux locaux sont exclus de Git.

## V0.3.6 — installation et corrections de profils, 2 octobre 2026

Base exacte : `ce8d888629f613b84d3bac3a9831b27cfbea1845`, V0.3.5.
Les **960 tests de référence ont réussi, aucun ignoré**, avant modification,
ainsi que la compilation et le démarrage Qt. Le temps affiché lors de ce premier
passage inclut une longue interruption de session et ne mesure pas les performances.
Travail sur `feat/v0.3.6-auto-setup`, sans fusion dans `main`.

Application `0.3.6` ; scripts `0.3.0`, protocole `2`, challenge `0.1.0` et
progression `2` conservés. Les lecteurs Lua d'équipe et de carte n'ont pas changé.

**Résultat final : 1 167 tests réussis, aucun ignoré, 200,09 s**, avec Python
3.13.7, pytest 9.1.1, PySide6 6.11.2 et Lua 5.1 local. Les 960 cas historiques
sont conservés, avec deux attentes adaptées à la demande sur les règles inactives,
et 207 nouveaux cas. Un passage précédent interrompu avait atteint 1 166 réussites
et un dépassement du délai Qt de déconnexion ; ce test a repassé isolément, puis
le passage complet ci-dessus a réussi sans modifier son délai ni sa logique.

### Régressions de profils et paramètres

L'inspection locale en lecture seule du cas signalé a trouvé un profil déjà
enregistré en mode normal avec zéro règle. Les traces disponibles situaient la
génération de l'aperçu personnalisé à trois règles après cette création, sans
nouvelle sauvegarde correspondante. Cette observation ne prouve pas une perte
de règles pendant la désérialisation ; aucun profil utilisateur n'a été réécrit.

Un défaut d'interface distinct a été reproduit : après création d'un nouveau
profil, la page pouvait conserver l'ancien identifiant sélectionné, même avec
le même nom et la même seed. La sauvegarde relit désormais son résultat exact
et sélectionne le nouvel ID. L'aperçu non enregistré est signalé explicitement.

Les régressions parcourent génération → modèle → fichier → nouvelle instance →
affichage → reprise. Blanc 2 + Classic Nuzlocke conserve exactement Nuzlocke,
Mort permanente et Species Clause, ainsi que jeu, mode, seed et preset. Les
profils personnalisés, paramètres actifs et profils normaux sont également couverts.
Les états Possible/Interdite n'activent aucun paramètre final. Monotype, Level Cap
et Catch Limit sont masqués ou exclus lorsqu'inactifs ; le type et le mode Monotype
restent visibles et persistés lorsqu'actifs. Deux attentes historiques ont été
adaptées à cette nouvelle spécification, sans supprimer les tests concernés.

### Vérifications synthétiques et interface

Les nouveaux tests couvrent découverte bornée, en-têtes des quatre jeux, ZIP et
collision du cache, installation Lua x86/x64 avec réseau simulé, confirmations,
rollback, erreurs de permissions, provenance locale, diagnostic avant lancement,
nettoyage, reconnexion et exclusion des scripts arrêtés. Une présence de DLL
n'est jamais assimilée à une console Lua testée.

Les rendus Qt Windows ont été inspectés à **1366×768 et 1920×1080**, avec rendu
hors écran aux dimensions exactes. L'assistant a aussi été inspecté à 980×720 :
Lua absent, installation prête, réparation partielle, détails et stockage. Le
contraste des panneaux et onglets a été corrigé après inspection. Les parcours
A–E des profils ont été exécutés sur des données synthétiques isolées, avec
fermeture/réouverture et reprise. Les captures restent sous `runtime/`, ignorées.
Elles ne prouvent aucune lecture de jeu réelle.

`compileall` réussit. Le vrai point d'entrée `app.main` affiche une fenêtre sous
Windows, exécute Qt et se ferme avec code 0. Le test de démarrage utilise un
catalogue copié dans un dossier temporaire et une découverte de disques vide ;
il attend la fin de la préparation avant de fermer.

### Essais réels sur copies isolées

Build : **DeSmuME 0.9.14 git#a779eb7 x64-JIT SSE2**, empreinte
`34fe290e387722f1b4320751bf0b0f50844079833c7dce57c273d6b054becac0`.
ROM Blanc locale, émulateur et sauvegarde copiés dans un RetroBat de test.
L'INI créé pour l'essai confine Battery, Lua, StateSlots et les autres sorties
dans ce dossier. Aucun clavier, déplacement ou combat n'a été automatisé.

| Étape | Résultat observé | Limite |
| --- | --- | --- |
| Jeu uniquement en ZIP dans le RetroBat de test | Détection `white / IRAF / FR / 0`, extraction contrôlée et profil enregistré | ZIP créé depuis une ROM locale, aucun téléchargement de jeu |
| DeSmuME sans DLL Lua | Diagnostic manquant, lancement non prêt | Diagnostic sur disque |
| Réparation réelle | Archive officielle téléchargée ; deux DLL x64 installées et empreintes/PE vérifiés | x86 examiné dans l'archive, pas exécuté dans DeSmuME |
| Cache | Réutilisation sans modification de date du `.nds`, archive inchangée | Chemin réel de 241 caractères ; les chemins >259 sont refusés avant extraction |
| Lancement par `GameModeService` | Processus et fenêtre du jeu identifiés par PID/chemin | Fenêtre externe, pas d'intégration ni mesure FPS |
| APIs Lua et protocole | Lua 5.1, `memory.readbyte`, `emu.frameadvance`, heartbeat et identité `IRAF / FR / 0`, profil `white_fr_rev0`, protocole 2 reçus | Chargement par autoload configuré uniquement dans l'INI de test |
| Équipe | Deux entrées réellement reçues ; second essai : espèce 499, niveau 19, PV 67/67 ; espèce 511, niveau 17, PV 46/46 | Lecture de la structure principale ; pas de comparaison visuelle de combat pendant cet essai |
| Zone | Valeurs brutes de carte reçues, zone nommée absente à l'écran de démarrage | Ne constitue pas une revalidation de la Route 3 |

Les deux essais locaux sont conservés dans `runtime/v036/01` et `02`. Le premier
rapport utilisait un champ `zone_received` trop large : il signifiait seulement
qu'un ID brut existait. Le second sépare `map_value_received=true` et
`named_zone_received=false` ; aucune zone nommée n'est revendiquée pour cet essai.
Le scénario de jeu utilisateur ci-dessous constitue une preuve distincte.

L'autoload officiel a été vérifié sur ces copies. Il utilise `[Scripting] AutoLoad`
et le script nommé comme la ROM dans `[PathSettings] Lua` ; voir les
[sources et limites](legacy-removal-2026-11-06.md). Le produit ne change pas silencieusement
cette politique globale ni les scripts personnels : **Run reste manuel dans le
parcours livré**. La création de session, le chemin à copier et l'ouverture du
dossier sont assistés. Aucun argument CLI Lua n'est inventé.

À la fin de chaque essai, SHA-256, taille et date des ROM, sauvegarde, INI,
exécutable et DLL originaux ont été comparés : **inchangés**. Les archives de
test sont également inchangées. Seuls les processus créés pour l'essai ont été
arrêtés ; aucune donnée de jeu, DLL, configuration ou trace locale n'est publiée.

Un dernier essai d'installation, sous `runtime/v036-installer-final/`, vérifie le
chemin final du cache : téléchargement officiel de 166 260 octets, installation
x64, second appel sans écriture, inventaire d'une archive dans le stockage, puis
nettoyage confirmé de cette seule archive. DLL et journal restent présents ;
exécutable original et copie gardent leurs empreintes et dates. Cet essai ne lance
pas l'émulateur et ne prétend donc pas valider à nouveau les APIs en exécution.

### Validation rapportée par l'utilisateur et limites acceptées

L'utilisateur confirme sur **Blanc FR rev0 / IRAF**, avec ce build DeSmuME,
identité, équipe, espèces, niveaux, PV et zone, dont Feuillajou, Gruikui et Route 3.
Il rapporte des changements immédiats de route, de soins et d'équipe hors combat.
Les PV ne suivent pas le combat en temps réel, puis se synchronisent à sa fin,
y compris un Pokémon à zéro PV. Ce comportement est accepté pour cette version.

**Les valeurs d'équipe sont garanties après synchronisation de la structure
principale, notamment en fin de combat.** Il s'agit de la limite fonctionnelle
observée sur ce jeu ; elle ne promet pas une compatibilité universelle. Noir,
Noir 2 et Blanc 2 conservent leurs propres statuts de validation. Les captures
réelles, structures de combat, application stricte, vitesse directe x2/x4 et
gestionnaire complet de parties restent hors périmètre.

Un profil reste une configuration réutilisable. Le suivi V0.3 continue de
persister automatiquement les événements applicables ; l'équipe affichée et
la durée de session ne sont pas encore un historique durable de run. Cela est
distinct de la sauvegarde Pokémon `.dsv` et du futur « Mes parties ».

## V0.3.5 Mode Jeu — 1er octobre 2026

Base : `e7fc0c20afb899579ecf5d7e6558525b443c6d0d`, branche
`feat/v0.3-nuzlocke-tracking`. Avant modification : **779 tests réussis, aucun
ignoré, 117,93 s**. Nouvelle branche : `feat/v0.3.5-game-mode`, sans fusion.
Application `0.3.5` ; scripts Lua `0.3.0`, protocole `2`, challenge `0.1.0` et
progression `2` conservés.

### Interface et non-régression

Après les dernières corrections : **960 tests réussis, aucun ignoré, 111,90 s**
avec Python 3.13.7, pytest 9.1.1, PySide6 6.11.2 et la DLL Lua 5.1 locale.
Les **779 tests historiques sont conservés**, avec 181 nouveaux cas couvrant
les réglages/contrôles (49), les sauvegardes (75), les services du Mode Jeu (32)
et son interface (25). Les tests de données de jeu demeurent synthétiques.
`python -m compileall -q app tools` réussit.

Les tests nouveaux couvrent notamment les profils par jeu, la migration en
mémoire, les conflits clavier, la conservation de l'INI et ses backups,
les chemins invalides, fichiers verrouillés et permissions refusées,
la copie vérifiée et la rétention, la confirmation de restauration et le refus
si un émulateur est ouvert, les états de vitesse demandés, le verrouillage des
profils pendant une session et la synchronisation des chemins vers Connexion Lua.
L'audit Git vérifie les exclusions, y compris les fichiers temporaires locaux
après interruption, et ne détecte aucun fichier interdit ni format de secret usuel.

Le point d'entrée natif Windows `tools.verify_ui --entrypoint` a affiché la
fenêtre, exécuté la boucle Qt puis fermé l'application proprement (code 0).
Les rendus du Mode Jeu à **1366×768** et **1920×1080** ont été inspectés : trois
colonnes accessibles, contrôles lisibles, équipe à six emplacements et panneaux
latéraux défilables. Le grand rendu a également été inspecté en bas de panneau.
Ces images utilisent exclusivement un profil et une passerelle **synthétiques** ;
elles restent dans `runtime/game-mode-ui-review/`, ignoré par Git, et ne prouvent
aucune lecture réelle d'équipe, de zone ou de capture.

### Essais réels sur copies isolées

Build observé : **DeSmuME 0.9.14 git#a779eb7 x64-JIT SSE2**.
SHA-256 du binaire : `34fe290e387722f1b4320751bf0b0f50844079833c7dce57c273d6b054becac0`.
La ROM Blanc, la sauvegarde et l'émulateur ont été copiés dans un dossier de
validation ignoré. Les chemins INI de Lua, sauvegardes et save states pointaient
exclusivement vers ce dossier. Aucun déplacement, combat, pression de touche
ou modification de mémoire Pokémon n'a été automatisé.

| Essai | Observation réelle | Limite de la preuve |
| --- | --- | --- |
| Lancement avec `LauncherService`, puis `GameModeService` | Lua 5.1 a répondu avec `IRAF`, compteur à 121 frames ; fenêtre retrouvée par PID + chemin, titre Pokémon Version Blanche | Ne revalide pas l'équipe ou les rencontres V0.3 |
| Export INI contrôles/graphismes/MAX puis x1 | Backup égal à l'INI précédent ; valeurs relues ; deux relancements réels réussis | Aucun facteur FPS mesuré, aucune pression de la nouvelle touche, qualité visuelle non comparée |
| Protection INI | Export refusé pendant que le processus de test s'exécutait | Pas une transaction avec un émulateur qu'un autre programme lancerait simultanément |
| Fenêtre externe | Titre lu ; appel de placement sur son rectangle courant, géométrie conservée | Pas de validation multi-écrans/DPI ni d'embedding |
| Save state | `savestate.save(0)` réel a créé `StateSlots/fixture.ds0` ; inventaire du slot 0 non vide et des neuf autres vides | Chargement du save state et miniatures non testés ; PCE n'injecte pas cette commande |
| Backups | Copies DSV de 524 410 octets vérifiées, rétention de deux copies après trois créations, restauration confirmée d'une copie de test vérifiée octet par octet | Aucun fichier original utilisé comme cible |
| Automatismes de session | Backups activés au lancement et à la fermeture produits par `GameModeService` après observation de l'arrêt de son processus | Timer périodique couvert par simulation, pas par attente réelle longue |

Avant/après chaque lancement, empreinte SHA-256, taille et date de modification
de l'INI et de la sauvegarde originaux ont été comparées : **inchangés**. Seuls
les processus créés pour l'essai ont été arrêtés. Les traces, copies, configs et
save states restent dans `runtime/v035-validation/`, exclus de Git ; aucun
chemin utilisateur ou fichier de jeu n'est publié.

### Ce qui reste préparé ou indisponible

- Les boutons de vitesse du Mode Jeu changent l'**état demandé**. Aucune commande
  directe ni mesure du facteur réel ; x1/MAX exportables au prochain lancement,
  x2/x4 à régler manuellement dans DeSmuME. Fast-forward et hotkeys sont documentés.
- Les options graphiques et le format clavier sont documentés pour le binaire
  identifié ; leur effet visuel et chaque touche doivent encore être essayés
  par l'utilisateur. Les builds inconnus restent sans export activé.
- Manettes, shaders, embedding, contrainte de save states et randomisation réelle
  ne sont pas implémentés. La conformité Monotype n'est pas déduite sans données.
- Les rencontres, captures et fuites réelles V0.3 restent indisponibles faute de
  lectures FR documentées. La V0.3.5 ne transforme pas les fixtures en preuve réelle.

Pour ces essais utilisateur non réalisés : **En attente de validation sur la machine utilisateur.**

## V0.3 en cours — 1er octobre 2026

Base : `f0f66e2c00e8ba53f39651fe1eaeb4e1713deedb`, branche
`feat/v0.2-desmume-bridge`. Avant modification : **598 tests réussis, aucun ignoré,
34,36 s**. Le travail V0.3 est sur `feat/v0.3-nuzlocke-tracking` ; aucune fusion.

Après implémentation et corrections : **779 tests réussis, aucun ignoré,
91,28 s** avec Python 3.13.7, pytest 9.1.1, PySide6 6.11.2 et la DLL Lua 5.1
locale. La suite existante est conservée. `compileall -q app tools` réussit.

Contrôles nouveaux, tous **synthétiques** pour les données de jeu :

- Cartes Noir/Blanc FR : adresses distinctes, uint16, regroupements sourcés,
  identité réelle du lecteur simulée, inconnues et transitions ; aucune adresse BW
  transférée aux suites BW2 et aucune fausse classification depuis un tampon ennemi.
- Protocole v1/v2, valeurs nulles, valeurs contradictoires, journal conservé malgré
  la perte des snapshots, acquittement après traitement et refus d'un autre jeu.
- Exécution du producteur Lua jusqu'au service Python et aux fichiers du profil
  pour capture, K.O., fuite joueur, fuite sauvage et résultat inconnu. Ces combats
  sont injectés comme **fixtures de contrat du lecteur**, sans offsets RAM inventés.
- Long flux de heartbeat ne remplissant pas le journal ; saturation à 256
  observations préservant les événements et signalant l'erreur ; reprise Lua et
  refus d'un index corrompu.
- Première rencontre, Species Clause active/inactive, zone déjà utilisée,
  changements de zone en combat, reconnexion et événements idempotents.
- Profil absent, mauvaise identité, règle inactive, migration d'anciens suivis,
  JSON corrompu et récupération après interruption entre les remplacements de fichiers.
- Interface : sélection explicite du profil, verrouillage pendant la session,
  résultat/restauration/historique et conservation du suivi automatique pendant
  une modification manuelle.

L'entrée native Windows `tools.verify_ui --entrypoint` a démarré puis fermé
l'application sans erreur. Des rendus des widgets Qt ont été inspectés à
**1060×640** et **1366×768** avec la police Segoe UI : sélection du profil,
capture factice et lectures de combat indisponibles sont lisibles. Ces rendus
utilisent un profil **« Démonstration synthétique »** et restent dans le dossier
ignoré `runtime/v03-ui/`. Ils ne prouvent aucune lecture d'une partie réelle.

**Aucun nouvel essai réel de rencontre n'a été réalisé pour V0.3.** Aucun
déplacement, combat ou choix de capture n'a été automatisé. Aucune ROM ni
sauvegarde utilisateur n'a été modifiée par ce travail. La validation réelle
V0.2 de l'équipe Blanc ci-dessous reste un résultat historique distinct.

Les cartes ont des sources et des tests synthétiques ; les lectures de combat
et de résultat des ROM françaises restent **non implémentées faute d'adresses
suffisamment documentées**. Le pipeline réel zone → rencontre → résultat → profil
ne fonctionne donc pas encore entièrement. **La V0.3 n'est pas terminée.**

**En attente de validation sur la machine utilisateur.** La
[procédure Nuzlocke](nuzlocke-tracking.md#validation-utilisateur-prioritaire--blanc-fr-rev0)
sépare l'essai de carte disponible maintenant des essais de rencontre bloqués
par les lectures manquantes. Les [sources de suivi](tracking-sources.md)
expliquent ce qui est retenu et ce qui n'est pas déduit.

## Historique de validation V0.2

## Extension aux quatre jeux Gen V — 30 septembre 2026

Le catalogue, les paramètres, le launcher, le protocole v1, la préparation Lua
et la page Connexion DeSmuME acceptent `black`, `white`, `black2` et `white2`.
Les profils français de révision 0 sont séparés :

| Jeu | Code | Profil | Compteur / début de l'équipe |
| --- | --- | --- | --- |
| Noir | `IRBF` | `black_fr_rev0` | `0x02234930` / `0x02234934` |
| Blanc | `IRAF` | `white_fr_rev0` | `0x02234950` / `0x02234954` |
| Noir 2 | `IREF` | `black2_fr_rev0` | `0x0221E408` / `0x0221E40C` |
| Blanc 2 | `IRDF` | `white2_fr_rev0` | `0x0221E428` / `0x0221E42C` |

Les décalages Blanc/Blanc 2 sont explicites dans les branches françaises de
PokeLua, avec sources épinglées dans [memory-map.md](memory-map.md).
Ils ne proviennent pas d'une supposition d'égalité entre versions.

La suite complète a réussi : **598 tests, aucun ignoré**, en 37,67 s,
avec Python 3.13.7, PySide6 6.11.2 et la DLL Lua 5.1 locale. La compilation et
le démarrage natif Qt (`tools.verify_ui --entrypoint`) ont aussi réussi.
Les quatre cartes d'accueil sont lisibles à 1060×640 et 1366×768.

Les tests synthétiques couvrent les quatre codes, les 32 permutations du PID
sur chaque profil, le transport Lua → JSON → Python et les douze associations
avec un profil étranger. Ces associations sont refusées avant toute lecture
d'équipe. Le protocole refuse aussi une identité dont `game_code` et `game_id`
se contredisent. Les anciens messages valides Noir/Noir 2 restent acceptés.
Les configurations V0.1 sont chargées sans réécriture, leurs chemins conservés
et les deux nouveaux chemins initialisés en mémoire. Les profils de challenge
restent au schéma `0.1.0`.

### Essai réel de Pokémon Blanc

Une copie de la ROM personnelle et une copie de la sauvegarde `.dsv` existante
ont été chargées dans un DeSmuME x64 isolé sous `runtime/white-validation/`.
L'exécutable et les DLL sont ceux de l'essai Noir 2 décrit plus bas ; la
configuration Battery/States/Lua de cette copie ne vise que ce dossier.
Le script et les services de production sont utilisés sans injection de
messages simulés. L'instrumentation locale de test utilise seulement
`joypad.set` pour les menus et `gui.gdscreenshot` pour lire les écrans rendus,
API documentées dans le
[moteur Lua DeSmuME](https://github.com/TASEmulators/desmume/blob/1275dc64f5d1f5ef18dc1bc1fa9e012024b6df1a/desmume/src/lua-engine.cpp).
Cette instrumentation ne fait pas partie des scripts distribués.

Le pont a reçu `hello`, `heartbeat`, puis `party_update` et identifié
`white / IRAF / FR / 0`, avec `white_fr_rev0`. Les données d'équipe effectivement
reçues depuis la RAM sont :

| Place | Espèce, identifiant national | Niveau | PV actuels / maximum |
| --- | --- | --- | --- |
| 1 | Feuillajou, `511` | 15 | 6 / 42 |
| 2 | Gruikui, `498` | 14 | 45 / 45 |

**La comparaison visuelle a réussi** : le menu Pokémon du jeu montre exactement
ces deux espèces, ces niveaux et ces PV. Les noms associés aux identifiants
nationaux sont confirmés par
[la table française PKHeX](https://github.com/kwsch/PKHeX/blob/09e7f18fbb33635e35cf9ffcbfd3322403780f8e/PKHeX.Core/Resources/text/other/fr/text_Species_fr.txt#L499-L512).
La page Qt de production a ensuite reçu trois nouveaux messages du même
producteur DeSmuME réel et affiché cette équipe, le code `IRAF`, la révision 0
et le profil `white_fr_rev0`. Aucune valeur n'a été injectée dans le protocole
pour obtenir ce résultat.

Le statut du profil Blanc est donc **`real_sample_verified`** : un échantillon
réel comparé. Les trois autres profils conservent **`source_documented`**.
Les tests synthétiques restent un contrôle distinct et ne changent pas à eux
seuls ces statuts.

Après la fermeture du test, les **empreintes SHA-256 et dates de modification**
de l'archive ROM Blanc, de sa sauvegarde `.dsv` originale et de la configuration
DeSmuME d'origine sont inchangées. Le processus isolé a été arrêté. Les écrans
du jeu, le nom du joueur, les ROM et sauvegardes restent exclus de Git.
Les traces locales sont dans `runtime/white-validation/` : `result.json`,
`ui_result.json`, `party-real.png` et `ui-real-white-top.png`/`bottom.png`.

Le premier essai avait été interrompu par un verrou Windows/OneDrive sur
l'export de diagnostic `latest_state.json` du banc de test. Ce fichier n'est
pas le transport de production, qui emploie des noms de snapshots inédits.
Après correction de l'export du banc, l'essai complet ci-dessus a réussi.

Ces observations concernent cette ROM et cette équipe. Elles ne valident pas
toutes les situations de jeu, toutes les sauvegardes, les révisions différentes
ou les ROM modifiées. Noir, Noir 2 et Blanc 2 restent, pour leur **équipe réelle**,
**En attente de validation sur la machine utilisateur.** Noir 2 dispose déjà
d'une validation réelle du transport et de l'identité, détaillée ci-dessous.
La branche de travail reste `feat/v0.2-desmume-bridge` ; aucune fusion dans `main`.

## Historique V0.2 initiale — contrôles avant l'extension Blanc

Branche : `feat/v0.2-desmume-bridge`. Base V0.1 : `ac1fa31`, déjà publiée
sur `main`. Aucune fusion automatique dans `main`.

État à la date de ce premier essai, avant la validation Blanc décrite ci-dessus :
**transport réel et identification de Noir 2 validés. Lecture d'une équipe,
des niveaux et des PV : En attente de validation sur la machine utilisateur.**
Le décodeur d'équipe est expérimental ; la V0.2 n'est pas déclarée entièrement
validée pour ces lectures. Aucun mécanisme strict Nuzlocke n'est ajouté.

| Contrôle | Résultat observé |
| --- | --- |
| Suite complète, incluant les 191 tests V0.1 | **453 tests réussis**, aucun ignoré, 31,56 s |
| Compilation `python -m compileall -q app tools` | Réussie |
| Point d'entrée `python -m tools.verify_ui --entrypoint` | Fenêtre Windows, boucle Qt et fermeture propres, code 0 |
| Protocole/service/CLI | Types, versions, JSON incomplet, doublons, taille, sessions, timeout, reconnexion et arrêt couverts |
| Producteur Lua et décodeur | Lua 5.1 exécuté avec RAM synthétique ; comparaison aux attentes Python ; aucune preuve d'équipe réelle déduite de ces tests |
| DeSmuME → script de production → BridgeService | `hello`, puis heartbeat reçus ; identité `black2 / IREF / FR / 0` |
| Fermeture forcée de l'émulateur isolé | `disconnected` après 3,3 s sans message ; équipe absente |
| Redémarrage de ce DeSmuME, même session | Reconnexion ; séquence continue de 5 vers 6 puis 9 |
| Arrêt demandé par Python | Marqueur `stop` consommé ; `emulator_closing`, séquence 10 |
| CLI réel, surveillance de 12 s | Code 0 ; 40 messages, dont 39 heartbeat ; fréquence reçue d'environ 4,10/s sur cet essai |
| Interface Qt avec vrai producteur DeSmuME | « Connectée au script Lua », « Pokémon Noir 2 », `FR / IREF`, révision 0, équipe « Non disponible » après quatre messages |
| Panel diagnostic Qt | Rendu et défilement contrôlés aux résolutions 1366×768 et 1920×1080 |
| Intégrité des originaux | SHA-256 **et dates de modification inchangés** pour cinq fichiers contrôlés avant/après les essais |

### Installation et isolation du test réel

Le test utilise une copie de l'exécutable local
`DeSmuME-VS2022-x64-Release.exe`, renommée pour l'essai. Son empreinte SHA-256
est `34fe290e387722f1b4320751bf0b0f50844079833c7dce57c273d6b054becac0`.
Le binaire n'expose pas de version produit exploitable : aucune version
DeSmuME non vérifiée ne lui est attribuée.

Les DLL Lua x64 `lua51.dll` et `lua5.1.dll` viennent de
[l'archive du dépôt officiel DeSmuME épinglée](https://github.com/TASEmulators/desmume/blob/1275dc64f5d1f5ef18dc1bc1fa9e012024b6df1a/desmume/src/frontend/windows/lua/lua.7z).
Elles ont été placées uniquement à côté de la copie de test. L'installation
RetroBat originale, qui ne contenait pas ces DLL, n'a pas été modifiée.

Une copie `.nds` a été extraite de l'archive personnelle existante de Noir 2
français. Aucun jeu n'a été téléchargé. Le code `IREF` et la révision `0`
ont été lus d'abord dans son en-tête, puis réellement dans la RAM DeSmuME.
L'identité concorde ; cela ne certifie pas tous les octets d'une ROM ou d'un hack.

Le dossier ignoré `runtime/probe/` contient l'émulateur isolé, cette copie,
ses propres dossiers Battery/States et sa propre configuration. Le mécanisme
DeSmuME `[Scripting] AutoLoad=1` charge le Lua portant le nom de la ROM dans
le dossier Lua de **cette copie uniquement**. La prise en charge provient de
[main.cpp](https://github.com/TASEmulators/desmume/blob/1275dc64f5d1f5ef18dc1bc1fa9e012024b6df1a/desmume/src/frontend/windows/main.cpp#L3026).
Le launcher de l'application conserve la procédure manuelle documentée ;
aucune option CLI `--lua` n'a été inventée.

Les cinq originaux contrôlés sont l'archive de Noir 2, la configuration
DeSmuME d'origine et les trois fichiers de sauvegarde DS déjà présents.
Leurs chemins et leurs empreintes de sauvegarde restent dans les traces
locales ignorées, sans être publiés. Les processus de test ont été arrêtés.
La passerelle ne contient aucune écriture mémoire ; seules ses propres
configurations, séquences et publications JSON sont écrites par le pont.

### Limites observées et reproduction

Aucune sauvegarde Noir 2 contenant une équipe n'était disponible pour cet
essai. Au démarrage, le lecteur a rencontré un compteur nul et signalé
« Equipe non initialisee ou aucun Pokemon ». Il a publié `party_size: null`
et `party: null`, sans prétendre avoir mesuré une équipe vide. Aucun niveau,
PV ou identifiant d'espèce réel n'a donc été validé. Pokémon Noir et les
autres régions n'ont pas été testés dans un émulateur réel.

Pour terminer cette validation, suivre [la procédure de connexion](legacy-removal-2026-11-06.md),
ouvrir une partie française de révision 0 avec une équipe, puis comparer le
nombre de Pokémon, leurs niveaux et leurs PV affichés dans le jeu et dans
l'application. Relever le code/révision, le build d'émulateur et le profil
mémoire ; consigner les résultats sans publier la ROM ni la sauvegarde.
Une erreur doit rester une lecture indisponible, pas être remplacée par une
valeur supposée. Les sources et limites de révision sont dans
[la cartographie mémoire](memory-map.md).

Les essais CLI et interface ont utilisé le **script et les services de
production**, sans injection de faux messages. Le rendu Qt de cette page
a été capturé hors écran avec les messages du vrai DeSmuME. Le contrôle
séparé du point d'entrée a utilisé le plugin Windows natif.

Les preuves brutes de cette machine restent localement dans le dossier
ignoré `runtime/probe/` : `production_result.json`, `cli_result.jsonl`,
`ui_result.json` et `ui_real_bridge.png`. Elles peuvent être inspectées ici ;
elles ne sont pas requises pour lancer l'application et ne sont pas versionnées.

Les tests Lua nécessitent un moteur Lua 5.1 de l'architecture du Python de
test (`PCE_LUA51_DLL`). Sur cette machine, la DLL officielle a été utilisée :
aucun test n'a été ignoré. Sans cette DLL sur une autre machine, pytest indique
explicitement les cas ignorés ; un résultat avec des skips ne prouve pas
l'exécution du décodeur.

## Historique : vérification de la V0.1

Contrôles exécutés le 29 septembre 2026 sous Windows, avec Python 3.13.7,
PySide6 6.11.2 et pytest 9.1.1.

## Reprise et publication de la V0.1

Le 29 septembre 2026, la V0.1 a été réauditée dans le dossier de travail renommé.
La suite a de nouveau réussi (**191 tests**, 13,46 s), ainsi que la compilation et
l'ouverture/fermeture du véritable point d'entrée Windows. Le code V0.1 a été conservé.
Les exclusions Git racine couvrent aussi les secrets, les ROM en majuscules, les
save states DeSmuME et les configurations placées hors du sous-dossier applicatif.
`python -m tools.audit_repository` vérifie ces exclusions et les fichiers déjà suivis
sans afficher de contenu sensible. Aucun fichier interdit ni format de secret usuel
n'a été détecté dans les fichiers suivis avant publication.

## Résultats

| Contrôle | Résultat |
| --- | --- |
| Suite complète `python -m pytest -q --tb=short` | **191 tests réussis**, 10,98 s |
| Compilation des modules `python -m compileall -q app tools` | Réussie |
| Point d'entrée réel `app.main`, plugin Qt `windows` | Fenêtre visible, boucle d'événements exécutée, fermeture propre, code 0 |
| Parcours Qt natif | Génération de 5 règles, sauvegarde, rechargement et navigation réussis |
| Roue Monotype | Animation terminée ; type sous le pointeur identique au résultat logique |
| Chemins invalides | Message français, aucun processus lancé |
| Fichiers ROM/sauvegarde sentinelles | Octets et date de modification inchangés après le test du launcher |
| Lecture de contenu par le launcher | Aucune ouverture de ROM ou de sauvegarde |
| Corruptions JSON | Erreurs contrôlées, données existantes préservées ; Unicode invalide et imbrications excessives couverts |

Les tests Qt utilisent `QApplication`, `QTest` et `QSignalSpy`, sans dépendance pytest-qt.
Les animations sont attendues par leur signal de fin, avec une échéance maximale.
Les profils des tests et du parcours de démonstration sont créés dans des dossiers temporaires.

## Résolutions et captures

La fenêtre a été vérifiée en **1280×700 de surface cliente**, adaptée à un écran
1366×768 avec les bordures Windows, et en **1880×980**, adaptée à 1920×1080.
Les pages longues utilisent le défilement vertical ; aucun débordement horizontal
de page n'a été détecté. Le dialogue Monotype tient dans 850×650.

Le parcours natif utilise le plugin Qt Windows. Le grand rendu utilise le plugin
Qt offscreen, car le bureau disponible borne la taille des fenêtres natives.
Les polices Segoe UI et Segoe UI Symbol sont chargées pour les captures offscreen.

- [Accueil, petit écran](screenshots/accueil-1366.png)
- [Accueil, grand écran](screenshots/accueil-1920.png)
- [Création du challenge](screenshots/challenge-1366.png)
- [Aperçu et sauvegarde](screenshots/challenge-apercu-1366.png)
- [Catalogue des règles](screenshots/regles-1366.png)
- [Profils](screenshots/profils-1366.png)
- [Paramètres](screenshots/parametres-1366.png)
- [Roue Monotype](screenshots/monotype.png)

## Reproduire les contrôles

Dans `pokemon-challenge-engine`, avec l'environnement livré dans le parent :

```powershell
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m compileall -q app tools
..\.venv\Scripts\python.exe -m tools.verify_ui --entrypoint
..\.venv\Scripts\python.exe -m tools.verify_ui --offscreen
..\.venv\Scripts\python.exe -m tools.verify_ui
```

Le dernier outil ouvre brièvement l'interface, crée des captures dans `docs/screenshots`
et ferme ses fenêtres. Il ne lance pas DeSmuME et ne configure pas de chemin de jeu.

## Limites de la vérification V0.1 d'origine

Aucune ROM personnelle et aucun émulateur réel n'ont été utilisés. La création du
processus DeSmuME est testée avec un substitut ; le chargement effectif d'un jeu devra
être confirmé après configuration des chemins de l'utilisateur.

Aucune application stricte des règles, communication Lua, écriture mémoire ou
randomisation de ROM n'est implémentée. La sauvegarde d'un profil est atomique par
fichier, sans transaction globale entre ses trois fichiers.
