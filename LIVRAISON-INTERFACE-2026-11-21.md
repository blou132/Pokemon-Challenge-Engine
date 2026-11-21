# Pokémon Challenge Engine 0.5 — livraison Windows du 21 novembre 2026

La refonte est construite ; les contrôles de construction, d'archive et de
préservation décrits ci-dessous sont réussis.
**La recette finale du jeu reste bloquée sur cet ordinateur : le 21 novembre,
Windows Smart App Control refuse le composant melonDS non signé (erreur 4551).**
Le même build avait lancé le jeu, affiché les deux écrans et enregistré un état
le 16 novembre. La reprise de cet état dans le nouvel EXE n'est pas déclarée
validée. L'archive est une livraison candidate, pas une validation complète de
son fonctionnement avec la politique Windows actuelle.

## Sources et changements

Le build B vient du commit `cc67cdd8e37b87a0934aac3b9c6fb1ac278e1b73`, sur
`feat/melonds-integration`. Le checkout était propre lors de la construction.
Les 187 sources embarquées correspondent exactement à ce commit. Ce rapport
est ajouté séparément à la racine pour conserver cette correspondance.
La livraison concerne la branche de développement ; aucune fusion dans `main`.

- Navigation : **Accueil, Mes parties, Challenges, Règles, Paramètres**.
- Accueil : neuf cartes groupées par génération ; le jeu choisi reste fixe
  pendant la création. Configuration et nom suffisent pour préparer l'aventure.
- Création : vérification SHA-256, copie indépendante, transformations sur la
  copie privée ; le lancement attend une action **Jouer** explicite.
- Challenges : création, édition, duplication et suppression de configurations
  réutilisables. L'import de sauvegarde possède un parcours distinct.
- Jeu : deux images DS au centre, commandes à gauche et informations du
  challenge à droite ; panneaux masquables et fermeture du moteur intégrée.
- melonDS devient l'unique moteur. Les lanceurs DeSmuME/RetroBat et passerelles
  Lua sont supprimés ; seuls les lecteurs de données historiques nécessaires
  à la migration restent présents.
- Les cinq jeux Gen IV restent classiques, sans transformations ni lecteur
  d'équipe Gen V appliqué à leur mémoire.

Le [rapport de refonte](pokemon-challenge-engine/docs/interface-refactor-2026-11-15.md)
détaille les changements, revues et corrections. Ses étapes de livraison
étaient encore ouvertes lors du gel des sources ; leur état actuel est ici.

## Application Windows et archive

Dossier : `runtime/windows-v05-interface-20261115b/`.

| Artefact | Emplacement dans ce dossier |
| --- | --- |
| Application | `dist/Pokemon-Challenge-Engine/Pokemon-Challenge-Engine.exe` — conserver tout son dossier de dépendances. |
| ZIP portable | `Pokemon-Challenge-Engine-0.5.0-windows-x64.zip` — 474 582 767 octets. |
| Sources complémentaires melonDS | `Pokemon-Challenge-Engine-melonDS-dependency-sources.zip` — à conserver avec la distribution. |

| Fichier | SHA-256 |
| --- | --- |
| ZIP | `b2466382186f23a32f6616524028e48f356a9eab251a390d32664f1178e4a5af` |
| EXE | `64ee0342ce4d24f77ee909e6c49d05615260923f95f33e7bdaeef80e64a6f6d1` |
| Annexe de sources | `e7f2937a5908e05d87e1ec3c46386a1b36622f9e30472a322132e3230643082c` |

Construction terminée le 16 novembre avec code 0 en **173,58 s**, avec
PyInstaller 6.22.3 et PySide6 6.11.2. Les composants sont melonDS `1.1-pce.2`
et Randomizer `temurin-21.0.12.1+1-zx-4.6.1`.

L'audit a contrôlé **1 175 fichiers**, dont **187 sources applicatives**,
**118 fichiers melonDS** et **497 fichiers Randomizer** : CRC, SHA-256,
égalité entre build et extraction, sources et notices, binaire x64 graphique,
icône et version 0.5.0. Aucune ROM, sauvegarde ni manifeste personnel interdit
n'est présent dans l'archive. Les cinq archives des sources Qt sont incluses
dans les contrôles de redistribution.

L'EXE a été extrait physiquement hors du dépôt dans
`%LOCALAPPDATA%\PCEChecks\i15b\Pokemon-Challenge-Engine` et exécuté sans
variables de développement Python, Qt ou Java.

## Tests et portée

| Contrôle | Résultat |
| --- | --- |
| Suite pytest complète | **2 570 tests réussis**, aucun échec, 683,08 s. |
| Derniers ajustements visuels | **225 tests ciblés réussis** après la collecte de la suite complète. |
| Packaging | **33 tests réussis**, 2,91 s. |
| Correction du pavé numérique | Deux erreurs pression/relâchement reproduites, puis **94 tests réussis**, dont six nouveaux cas ; 31,51 s. |
| Préparation de la recette B | **8 tests synthétiques réussis**, 2,21 s. |
| Interface | **52 captures** Qt offscreen à 1060 × 640, 1366 × 768 et 1920 × 1080. |
| Bibliothèque depuis les EXE | L'EXE du build et celui extrait retrouvent chacun **9 jeux**, **0 import**. |
| Self-test du véritable EXE | Deux ouvertures isolées ; même aventure synthétique et **3 badges conservés**, captures, sorties normales et stderr vides. |

La suite complète précède les derniers ajustements visuels et la correction
clavier, couverts par leurs lots ciblés. Ces nombres se recoupent et ne
s'additionnent pas en un total de tests distincts. Le self-test utilise une
bibliothèque isolée vide : son catalogue compte neuf jeux DS pris en charge
et Emerald prévu, sans importer ou lancer de jeu réel.

Une matrice native antérieure a démarré les **neuf jeux** sur des copies
indépendantes : deux images, transmission clavier/tactile, relâchement à la
perte de focus, absence de fenêtre de jeu native externe, fermeture normale
et contrôle préalable de reprise. Blanc a sauvegardé et rechargé un état,
y compris dans un nouveau processus. Cette matrice précède la recette du
nouvel EXE et ne remplace pas son essai de reprise restant.
Voir le [rapport natif](pokemon-challenge-engine/docs/melonds-display-validation-2026-11-12.md).

La création réelle Blanc **Randomizer + Monotype** a également produit une
ROM privée en **72,42 s**, profil conservé, UPR ZX puis transformation PCE des
starters, contrôle de reprise réussi et aucun lancement automatique. Cet essai
ne constitue pas une partie jouée sur la ROM transformée.

## Essai réel de l'EXE corrigé et blocage actuel

Une aventure Blanc classique séparée a été créée dans
`%LOCALAPPDATA%\PCEChecks\d16` :
`b5d5c347-0fb0-46c6-aa02-d2bd24f92b56`.

Le **16 novembre**, l'interface a préparé une copie indépendante sans démarrage
automatique, puis Jouer a lancé melonDS. Les captures et la lecture du transport
vidéo prouvent l'affichage intégré et des images renouvelées, sans fenêtre
native externe. L'événement Fin du pavé numérique a été envoyé sans reproduire
le `TypeError`. La commande **Enregistrer un état**, slot 1, a reçu un accusé
natif `save_state: ok`. Les deux premières sessions application/moteur ont
ensuite terminé avec code 0. La seconde a redémarré le moteur ; aucun chargement
d'état n'y a été attesté avant son arrêt.

Le **21 novembre**, l'EXE retrouve la même aventure, sa ROM et son fichier
d'état intacts. Au lancement, Windows refuse `melonDS.exe` : erreur 4551,
événements Code Integrity **3033/3077** et Smart App Control **3118**. La copie
refusée a le même SHA-256 que le composant inventorié, le build et l'extraction :
`a2c8523b3f189aef55c63a67029b62f6590a25a699bd844ba8e670aa37356711`.
Sa signature Authenticode est `NotSigned`. Aucun certificat de signature de
code n'a été trouvé dans les magasins personnels CurrentUser/My et
LocalMachine/My. L'application de test a été fermée normalement, code 0.

Le chargement effectif de l'état dans cet EXE reste donc **à valider**. Aucun
réglage de sécurité Windows n'a été modifié. La voie documentée consiste à
signer les binaires concernés avec un certificat reconnu, puis à reconstruire
les inventaires et l'archive et reprendre cette recette.
Voir [la documentation Microsoft sur la signature pour Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control).

## Préservation personnelle

La bibliothèque demeure dans
`%LOCALAPPDATA%\Pokemon-Challenge-Engine\library` et sert au développement,
aux EXE et au portable sans réimportation. Aucun fichier personnel n'est
embarqué dans la distribution publique.

Les deux comparaisons finales du **21 novembre**, avec les relevés préalables
des 15 et 16 novembre, réussissent : **19 fichiers inchangés** — neuf archives
sources, neuf ROM maîtresses et le manifeste. SHA-256, taille, date de
modification et identité des fichiers concordent. La ROM privée et le fichier
d'état de `d16` sont aussi identiques après les réouvertures.

L'aventure du premier essai que l'utilisateur a jouée dans
`%LOCALAPPDATA%\PCEChecks\d15` reste conservée et exclue des manipulations de
la campagne `d16`. Elle n'a pas été déplacée dans le dossier d'aventures par
défaut : sa reprise utilise ce même `--data-dir`. Les fichiers de test sont
conservés localement ; aucun nettoyage de données utilisateur n'a été effectué.

## Limites et suites nécessaires

- Terminer la signature compatible avec la politique Windows, puis valider
  le rechargement de l'état dans l'EXE et le nouveau package signé.
- Le texte **« Save states : non géré »** est encore statique et ambigu : la
  politique `unmanaged` autorise bien save/load, mais ce libellé ne reflète pas
  les autres politiques. Les commandes restent contrôlées par le service.
- Le suivi ne commence qu'après une observation d'équipe valide. Ainsi `d16`
  reste `preparing`, sans `started_at` et sans temps suivi pendant l'intro.
  Les sessions Gen IV limitées à identité/heartbeat n'ont pas ce chronométrage
  automatique. L'état du suivi ne décrit pas l'état du moteur.
- Aucune aventure complète, manette physique ni nouvelle sauvegarde depuis
  le menu du jeu n'a été validée. Un save state n'est pas cette sauvegarde.
- Les mesures audio antérieures attestent une sortie sur certaines scènes,
  sans évaluation de sa qualité. Le compteur d'images publiées n'est pas une
  mesure des FPS d'émulation ; aucune amélioration de performances annoncée.

## Preuves locales

Les chemins suivants sont privés et exclus des commits :

- `runtime/interface-refactor-20261105/full-suite-02/`, `screenshots-04/`,
  `packager-final-20261115.log`, `real-creation-transformation-20261113.json`.
- `runtime/nd06f4a6/report-final.json`.
- `runtime/interface-final-20261115b/build-20261115b.json`,
  `keypad-related.log`, `delivery-validation-20261115b/` : inventaires,
  vérifications EXE, self-test et préservation avant/après.
- `runtime/interface-final-20261115b/frozen-ui-20261116/` : captures,
  accusé de sauvegarde, empreintes, sorties des processus,
  `windows-policy-block-20261121.json`, `windows-signature-proof-20261121.json`
  et `live-validation-final.json`.
- `runtime/interface-refactor-20261105/delivery-validation-20261115/preservation-after.json`.

Ce rapport clôt les vérifications de construction, d'archive et de préservation.
Il garde ouverte la recette de jeu bloquée par Windows et distingue les
observations du 16 novembre des possibilités effectives du 21 novembre.
