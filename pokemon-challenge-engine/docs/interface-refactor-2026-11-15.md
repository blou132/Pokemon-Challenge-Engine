# Refonte de l'interface — validation avant construction, 15 novembre 2026

Ce rapport décrit l'état vérifié des sources sur `feat/melonds-integration`,
depuis la référence `124393007419590888df3238d94372ca05efb653`. Il précède
la construction de la nouvelle distribution. Il ne valide ni son futur EXE,
ni son ZIP, ni un commit ou une publication. Le compte rendu de livraison
complémentaire sera conservé à la racine du dépôt, hors du snapshot applicatif.

La [spécification](superpowers/specs/2026-11-05-interface-refactor-design.md)
et le [plan](superpowers/plans/2026-11-05-interface-refactor.md) définissent
le périmètre. L'application conserve la mention « en validation ».

## Comportement livré dans les sources

La navigation comporte Accueil, Mes parties, Challenges, Règles et Paramètres.
L'Accueil fixe l'un des neuf jeux ; la création intégrée demande une configuration
et un nom, prépare une copie privée puis laisse l'utilisateur choisir Jouer.
La création ne lance pas le moteur. Les challenges réutilisables peuvent être
créés, modifiés, dupliqués et supprimés indépendamment des aventures existantes.

melonDS est l'unique moteur. Ses deux écrans natifs sont transmis au widget PCE
par IPC Windows ; les commandes et le suivi restent liés à l'aventure demandée.
Les lanceurs DeSmuME, l'autoload et les ressources Lua sont retirés. Les formats
historiques nécessaires à la conservation et à la
[migration](melonds-migration.md) restent pris en charge.

La bibliothèque permanente reste à
`%LOCALAPPDATA%\Pokemon-Challenge-Engine\library`, commune au développement,
à l'EXE et au mode portable. Chaque création contrôle la maîtresse par SHA-256
et transforme uniquement une copie indépendante. Gen IV reste classique,
sans transformation ni décodage d'équipe avec les structures Gen V.

## Vérifications automatiques et visuelles

| Contrôle | Résultat et portée |
| --- | --- |
| Suite complète, seconde exécution | **2 570 tests réussis**, aucun échec, en **683,08 s** ; processus terminé avec code 0, durée totale du pilote 688,92 s. |
| Tests UI complémentaires | **225 réussis** : 40 en 21,15 s et 185 en 27,92 s, pour les corrections finales de présentation et de parcours ; codes de sortie 0, preuves conservées dans les sorties d'exécution de la session. |
| Packaging et inventaire des sources | **33 réussis** en 2,91 s ; cela valide les contrôles automatisés, pas encore le nouvel artefact Windows. |
| Captures finales | **52 PNG** dans `screenshots-04`, dont les pages à **1060×640**, **1366×768** et **1920×1080** ; rapport de dimensions `OK`. |

Les journaux privés sont sous `runtime/interface-refactor-20261105/` à la racine
du dépôt : `full-suite-02/pytest.log`, `full-suite-02/summary.json`,
`packager-final-20261115.log` et `screenshots-04/verification.json`.
Les captures utilisent des données synthétiques et le rendu Qt offscreen :
elles ne constituent pas des images de jeu réel ni une validation d'un EXE.
Les lots ciblés recoupent la suite complète et ne s'additionnent pas en un nombre
de tests distincts.

La première suite avait 8 échecs et 2 544 réussites. Les tests du dialogue de
création et de l'ancien démarrage ont été adaptés à l'Accueil, aux copies privées
et à l'absence de lancement automatique. Les attentes des messages, onglets et
cartes ont été actualisées. Le refus du lecteur historique et les protections
Gen IV sont testés explicitement ; les tests de transformation utilisent le
dossier effectif `play-melonds` au lieu de supposer `play`. Le helper d'attente Qt
laisse aussi les workers Python reprendre le GIL. Les contrôles d'isolation,
de reprise, de sauvegardes et de suppression restent exercés.

## Essais réels et protection de la bibliothèque

Les neuf jeux ont passé la matrice native sur des copies de validation : Noir,
Noir 2, Diamant, Or HeartGold, Perle, Platine, Argent SoulSilver, Blanc et Blanc 2.
Le rapport privé `runtime/nd06f4a6/report-final.json` confirme les deux images,
les entrées clavier et tactiles transmises, le relâchement à la perte de focus,
l'absence de fenêtre native de jeu externe, la fermeture normale et le contrôle
préalable de reprise. Blanc a également sauvegardé et rechargé un état natif,
y compris après redémarrage. Les limites détaillées sont conservées dans le
[rapport d'affichage natif](melonds-display-validation-2026-11-12.md).

Un essai réel de `RunCreationService` sur Blanc, avec un challenge enregistré
Randomizer + Monotype, a produit une ROM privée en **72,42 s**. L'ordre vérifié
est UPR ZX puis la transformation des starters PCE, calculée sur la ROM dérivée.
Le profil est conservé, le contrôle de reprise réussit et aucune activation ni
émulation automatique n'a lieu. Cet essai ne prouve pas une partie jouée sur
la ROM transformée. Preuve privée :
`runtime/interface-refactor-20261105/real-creation-transformation-20261113.json`.

Dans chacun de ces deux rapports, les **19 fichiers protégés** — neuf archives
sources, neuf maîtresses et le manifeste permanent — ont les mêmes SHA-256,
tailles et dates de modification avant et après. Les jeux n'ont pas été
réimportés ; seuls les processus lancés pour les essais ont été fermés.
Un dernier contrôle reste nécessaire après la construction et les essais de
distribution. Les règles de stockage figurent dans le
[guide de bibliothèque](personal-library-2026-11-05.md).

Ces essais natifs portent sur le widget et le démarrage, pas sur une aventure
complète ni sur la navigation de l'EXE final. Aucune manette physique n'a été
actionnée. Les pics audio Windows prouvent une sortie sur les scènes non
silencieuses, sans jugement sur sa qualité. La cadence de publication du
framebuffer n'est ni une mesure des FPS d'émulation ni une promesse de 60 FPS.
Le cycle de save state de Blanc ne démontre pas une nouvelle sauvegarde depuis
le menu du jeu. Le suivi Gen IV reste limité à l'identité et au heartbeat.

## Revue indépendante et corrections

Trois défauts concrets ont été reproduits puis corrigés et revérifiés :

- **Identité pendant un lancement en attente** : demander B pendant l'écriture
  préalable de A pouvait invalider le callback de A et bloquer la session.
  `MainWindow` contrôle désormais `launch_busy` avant de changer la demande ;
  les chemins d'accusé réussi et d'erreur libèrent correctement l'attente.
- **Bibliothèque absente** : une ancienne référence externe pouvait être utilisée
  silencieusement pour créer une aventure. Avec une bibliothèque fournie,
  l'absence de sa maîtresse bloque désormais la préparation.
- **Disposition non prise en charge** : le choix Hybride pouvait produire une
  disposition Automatique. Le sélecteur expose seulement les trois dispositions
  réellement prises en charge, avec leurs identifiants explicites.

Le packager copie également la liste exacte des sources inventoriées, y compris
les documents imbriqués. Il refuse les fichiers interdits avant copie, vérifie
chaque empreinte copiée et détecte une modification des sources pendant le build.
Les trois nouveaux tests de cette copie ont aussi été exécutés indépendamment.
Les guides actifs ont été actualisés et leurs liens locaux vérifiés.

## Travail restant avant livraison

Il reste à construire EXE et ZIP depuis les sources figées, contrôler le contenu,
les licences et les sources redistribuées, essayer l'EXE extrait hors du dépôt,
vérifier la découverte des neuf jeux et refaire le contrôle final de préservation.
Les empreintes des artefacts et la portée de ces essais seront consignées dans
le compte rendu de livraison. Aucun commit, push ou merge n'est attesté ici.
La recette est décrite dans [la distribution Windows](windows-distribution.md).

## Complément du 16 novembre : clavier du build essayé

Le premier EXE extrait a permis de créer et lancer une aventure Blanc hors du
dépôt, avec les deux écrans intégrés. Un événement Fin provenant du pavé
numérique a cependant révélé une conversion incorrecte de `KeyboardModifier`
en entier sous PySide6 6.11.2. La pression et le relâchement utilisent désormais
la valeur du flag Qt. Les deux erreurs ont été reproduites avant correction ;
**94 tests ciblés passent** ensuite, dont six nouveaux cas couvrant le pavé,
la propagation des événements et les raccourcis du parent. Le journal privé est
`runtime/interface-final-20261115b/keypad-related.log`.

Cette correction impose une nouvelle construction. L'utilisateur ayant utilisé
l'aventure du premier essai, ses fichiers restent conservés séparément et ne
servent pas aux essais de fermeture/reprise de la nouvelle livraison. Les
résultats de cette seconde construction figureront dans le compte rendu
complémentaire à la racine du dépôt.
