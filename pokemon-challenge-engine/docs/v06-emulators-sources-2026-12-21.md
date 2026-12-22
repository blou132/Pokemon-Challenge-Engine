# V0.6 — Sources des émulateurs et état de l'audit

Relevé du 21 décembre 2026. Les archives sont conservées dans `runtime/v06-upstream-20261221`, hors de Git et hors du paquet PCE. Elles ne sont ni installées ni intégrées à l'application. Aucun émulateur téléchargé n'a été exécuté.

| Projet et archive Windows | Source du projet | Licence principale annoncée | SHA-256 calculé localement |
| --- | --- | --- | --- |
| mGBA 0.10.5 x64 portable | [Téléchargements mGBA](https://mgba.io/downloads.html) | MPL-2.0 | `b497a57c7d9093834dadc64f33a90f7c411439c21fdb8a0143255a45ea37563a` |
| Project64 3.0.1 ZIP | [Versions publiques Project64](https://www.pj64-emu.com/public-releases) | GPL-2.0 ; dépendances à vérifier | `f8be471f105e844e32589d21f3c1ee466d5ff4d93b8b7aff69e1badf511faf7f` |
| Dolphin 2609b x64 | [Versions Dolphin](https://dolphin-emu.org/download/) | GPL-2.0 ou ultérieure ; composants à vérifier | `926eb7594d885b4fba8fd9807058d90618efab4b3d75d1ef297022ba14925133` |
| Azahar 2127.1.1 MSVC x64 | [Publication Azahar](https://github.com/azahar-emu/azahar/releases/tag/2127.1.1) | GPL-3.0 ou ultérieure ; composants à vérifier | `8112649fa70d582d3df3659991b369b50278c37782cd2881d52cc462fbad22d1` |
| Cemu 2.6 x64 | [Publication Cemu](https://github.com/cemu-project/Cemu/releases/tag/v2.6) | MPL-2.0 ; dépendances à vérifier | `a6bcc2bc42a362d10213819948f3152fae7d47f70067f25939b51d3ddcfb0896` |
| Eden 0.2.1 MSVC x64 | [Versions Eden](https://git.eden-emu.dev/eden-emu/eden/releases) | GPL-3.0 ; composants à vérifier | `ff498e5da9630216926ac3cbe9fb493b14930665c728a40a8f5b59507fdd7ebf` |
| Eden NX2 du 29 octobre 2026 | [Publication du fork Takoroka](https://git.eden-emu.dev/Takoroka/eden-nx2/releases/) | GPL-3.0 ; composants à vérifier | `be64e20df9464b633d83e1dcb1a55bfb05682adc8121ac6fd50c6747eb2f9e58` |

**Eden NX2 est un fork distinct et sa publication est une préversion expérimentale**, pas une version stable officielle du projet Eden principal. Le choix du fork et sa provenance restent à confirmer avant intégration.

L'empreinte d'Azahar correspond au SHA-256 indiqué par la publication GitHub. Les autres empreintes ci-dessus identifient les fichiers téléchargés mais n'ont pas encore été comparées à une empreinte indépendante publiée par le fournisseur. Les exécutables principaux extraits uniquement pour inspection statique ont tous le statut Authenticode `NotSigned`.

La licence principale ne suffit pas à autoriser une redistribution : inventorier les dépendances, notices, sources correspondantes et éventuels actifs avant tout paquet. L'archive mGBA comprend des notices ; les archives Project64, Cemu et Azahar inspectées ne contiennent pas de fichier dont le nom comporte `license`. Les sources et notices nécessaires doivent donc être préparées séparément. La licence d'Azahar a évolué en GPL-3.0 ou ultérieure avec la branche 2127.

L'inventaire statique des ZIP confirme notamment huit DLL dans Project64, dont les modules Jabo, et 41 DLL dans Azahar, dont Qt et des bibliothèques multimédias. Leur présence ne prouve pas leurs conditions de redistribution : versions, licences et sources correspondantes restent à vérifier. Les ZIP Eden et Eden NX2 comprennent des notices de licences, dont la complétude n'a pas encore été établie.

L'[avis de sécurité Azahar GHSA-h74v-5mw8-qg8r](https://github.com/azahar-emu/azahar/security/advisories/GHSA-h74v-5mw8-qg8r) affecte les versions jusqu'à 2126.1.2 et indique une correction en 2126.2. La version téléchargée est ultérieure ; aucune analyse de sécurité exhaustive n'a été effectuée.

melonDS reste celui de PCE V0.5. Le 21 décembre, une lecture Windows indiquait Smart App Control à `0` ; aucun réglage n'a été changé. Les binaires non signés ne sont pas validés sous Smart App Control actif.

## Reprise du 22 décembre : bibliothèque 3DS et cœur mGBA

Huit archives personnelles 3DS ont été importées dans la bibliothèque persistante et leurs copies maîtresses relues et vérifiées. Les archives ont été lues sans exécuter leur contenu ; le contrôle CRC 7z, l'empreinte et la cohérence de l'en-tête ne constituent pas une authentification des jeux. Le rapport détaillé reste local dans `runtime/azahar-import-audit-local.jsonl`, hors du dépôt et des distributions. La compatibilité et le démarrage de ces jeux dans Azahar restent à vérifier. Les archives Eden contenant des exécutables n'ont pas été importées.

Le composant Azahar 2127.1.1 est préparé pour le développement local dans `tools/azahar` à partir de l'archive épinglée ; son inventaire a été vérifié. Ce dossier est exclu de Git. Sa préparation ne constitue ni une validation en jeu ni un audit achevé de redistribution.

Un cœur Libretro mGBA 0.10.5 construit localement à partir des sources officielles a produit images, audio et états lors d'essais techniques isolés. Le binaire de développement reste hors distribution : provenance, notices et dépendances doivent être examinées avant inclusion. L'interface commune et le processus isolé ne sont pas encore raccordés aux parties dans PCE. En particulier, la compatibilité des sauvegardes existantes et de l'horloge des cartouches GB/GBC doit être validée avant migration. Les aventures existantes continuent d'utiliser le lancement mGBA antérieur.

Le 22 décembre, les tests ciblés du cœur et de l'affichage et les 37 tests d'orchestration et d'intégration des parties ont réussi. La suite globale n'a pas terminé : un test Qt de disposition se bloque dans `QApplication.processEvents()` après une longue série, bien qu'il passe seul aux deux tailles testées. Ce blocage reste à diagnostiquer ; ne pas annoncer la suite complète comme réussie. Le contrôle local de préservation a confirmé les neuf archives DS dans leur nouveau sous-dossier `roms sources/ds`, leurs neuf maîtresses et le manifeste ; le rapport détaillé reste dans `runtime/preservation-azahar-import-20261222.json`.

## Reprise ultérieure : parcours natif GB limité

Le cœur Libretro local est maintenant sélectionné dans PCE pour Rouge, Bleu et Jaune dont le type de cartouche vaut `0x1b`, uniquement si la DLL de développement correspond à l'empreinte épinglée. Les autres cartouches conservent le lancement mGBA historique. Le parcours natif affiche les images, transmet les touches du clavier et envoie l'audio à Qt lorsque le format est accepté. La sauvegarde RAM est chargée avant la première image, régulièrement persistée sous verrou et précédée d'un backup avant remplacement ; une sauvegarde externe modifiée ou d'une taille incompatible est conservée et bloque l'opération.

Une aventure de validation indépendante avec la ROM personnelle Rouge a affiché des images dans PCE, ouvert une sortie audio, transmis une touche, enregistré puis rechargé un état natif et fermé sa session de progression ; maîtresse et copie ROM ont été revérifiées. Les états natifs sont distincts des anciens fichiers mGBA, liés à la ROM et au cœur, et leur restauration prévoit un retour arrière si le cœur refuse l'état. Un autre essai a vérifié la réouverture de données de sauvegarde synthétiques, et une cartouche synthétique exécutée par le véritable cœur a écrit sa propre RAM puis retrouvé la valeur après redémarrage. Le jeu réel n'a pas encore été sauvegardé depuis son menu et l'audio n'a pas été vérifié à l'écoute. Rapports locaux : `runtime/v06-pce-real-8f318e8227c74d28abadcbba76ea04bd/report.json` et `runtime/v06-libretro-real-e6c86fe36fdb499f95189728a4944ad9/report.json`.

Une lecture des manettes XInput est désormais raccordée au cœur GB lorsque PCE est au premier plan, en complément du clavier. Le décodage et la déconnexion sont testés avec des données synthétiques ; aucune manette physique n'a encore été testée. L'interface utilisée est documentée par [Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/xinput/nf-xinput-xinputgetstate).

La DLL testée demeure locale et n'est pas distribuée ; sa disponibilité dans un EXE, les licences de redistribution et la compatibilité des sauvegardes RTC et GBA restent à traiter. Les 56 tests ciblés du parcours mGBA, du cœur, des sauvegardes et de la navigation ont réussi. La suite globale et les essais Azahar réels ne sont pas validés.

## Essai Azahar avec une copie personnelle

Une aventure de validation indépendante de Pokémon X a permis d'identifier les deux fenêtres Azahar et de raccorder leurs surfaces à PCE. Après correction de la fermeture des deux fenêtres, l'essai Windows a fermé normalement le processus ; la maîtresse et la copie ROM ont été revérifiées. Le rapport est local : `runtime/a/embedding-report.json`. Les commandes, l'affichage visuel complet et la sauvegarde en jeu restent à vérifier.

Un autre essai dans un dossier plus profond a rencontré l'erreur Windows 206 lors de la création de l'arborescence de données 3DS. PCE refuse désormais le lancement si un chemin de sauvegarde représentatif atteint 260 caractères ; ce contrôle prudent ne garantit pas que tous les autres chemins créés par Azahar seront assez courts. La prise en charge durable des installations situées dans des répertoires plus profonds reste à développer, sans déplacer les anciennes aventures. La suite globale reste à exécuter entièrement.

À la fermeture d'une session Azahar, PCE crée désormais un backup privé vérifié du dossier de sauvegarde du jeu et de ses métadonnées, lorsqu'ils existent. Le contrôle utilise l'identité du jeu, n'inclut pas les autres fichiers du dossier utilisateur et ne supprime aucun ancien backup ; les données supplémentaires `extdata` ne sont pas incluses. Les tests portent sur des sauvegardes synthétiques : une sauvegarde créée depuis le jeu et sa restauration restent à valider.

## Point à vérifier avant Project64

Le [code source Project64 3.0.1-5664-2df3434](https://github.com/project64/project64/blob/3.0.1-5664-2df3434/Source/Common/Util.cpp) peut proposer de terminer un autre processus portant le même nom. L'exécutable téléchargé annonce cette révision dans ses métadonnées, sans preuve indépendante que le binaire correspond exactement à ces sources. L'adaptateur devra protéger les autres sessions avant tout lancement.

Des essais sans jeu ont été effectués sur une copie de travail séparée, avec `Check Running=0` dans sa configuration privée. Une boîte de bienvenue initiale masquée empêchait d'identifier la fenêtre principale ; les deux processus de ces essais ont dû être arrêtés. Un troisième essai, après vérification qu'aucune instance Project64 n'était active et définition d'une langue dans la configuration privée, a identifié la fenêtre principale et fermé le processus de test par message Windows. Ce résultat ne valide ni le rendu intégré ni les sauvegardes. La configuration et le comportement de fermeture en jeu devront être vérifiés avant d'activer Project64 dans PCE.

## Vérification de régression ultérieure

La suite a été exécutée en trois processus pour éviter le blocage Qt observé lors d'une exécution monolithique : 2 836 tests réussis et 7 ignorés hors `test_runs_ui.py`, puis 54 et 2 tests d'interface réussis. Les tests ignorés concernent la création de liens symboliques indisponible et les contrôles natifs melonDS sans compilateur ou sources configurés. Le détail local figure dans `runtime/v06-regression-20261222.log`. Les empreintes des neuf archives DS, des neuf maîtresses et du manifeste correspondent au relevé initial ; rapport local : `runtime/preservation-v06-post-tests-20261222.json`.

## Reprise suivante : chemins Azahar et horloge mGBA

Lorsque le chemin de sauvegarde Azahar dépasse la limite prudente, PCE essaie désormais un nom court Windows déjà existant, après avoir vérifié qu'il désigne le même exécutable et le même dossier utilisateur. Le lancement reste refusé si cet alias n'existe pas, n'est pas assez court ou ne correspond pas à l'aventure. Les backups utilisent aussi l'alias vérifié : sur le chemin long essayé, les API ordinaires ne voyaient pas les fichiers créés par Azahar sous leur nom long. Une aventure de validation Pokémon X a créé des données par son alias ; leur backup a été créé et relu. Après un premier arrêt forcé, un second essai laissant le jeu se charger a fermé le processus normalement ; la sauvegarde manuelle et la restauration demeurent à vérifier. Les données existantes n'ont pas été déplacées.

L'examen du cœur Libretro mGBA 0.10.5 montre que la mémoire RTC Game Boy est distincte de la RAM de sauvegarde, que le chargement effectif est différé au premier cycle et que l'écriture du suffixe RTC dépend du nettoyage ou de la fermeture interne. Lire seulement la RAM et la zone RTC avant fermeture ne suffit donc pas à garantir la conservation de l'horloge. Les cartouches RTC restent sur le parcours mGBA précédent ; aucune migration de sauvegarde n'a été effectuée.

Rouge Feu et Vert Feuille disposent maintenant du parcours natif, limité aux codes de cartouche correspondants et à une mémoire de sauvegarde de 128 Kio. Si une ancienne sauvegarde n'a pas cette taille, PCE conserve le parcours mGBA précédent. Sur des copies de validation des deux jeux personnels, le cœur a produit des images et de l'audio, créé et rechargé un état et retrouvé après redémarrage une sauvegarde synthétique de 128 Kio ; les maîtresses et les copies ROM ont été revérifiées. Une sauvegarde issue du menu du jeu et sa reprise restent à tester. Le rapport local figure dans `runtime/v06-gba-native-real-33838e30bbb44bbe8e75e36403c02a17/report.json`. Les GBA à horloge restent sur le parcours précédent.

Les 28 maîtresses enregistrées ont été relues et vérifiées par les services de bibliothèque : 9 DS, 11 mGBA et 8 jeux externes 3DS. Le relevé reste local dans `runtime/v06-all-masters-20261222.json`.

La lecture de la table d'import de la DLL Libretro locale ne révèle que `KERNEL32.dll` et des API du runtime C Windows. Cela ne suffit pas à établir les licences du binaire : la commande de liaison inclut notamment les sources `inih` (BSD-3-Clause) et `blip_buf` (LGPL-2.1 ou ultérieure). Leurs notices et les obligations applicables à cette compilation doivent être examinées avec les autres éléments du cœur avant sa distribution ; aucune inclusion dans un ZIP n'est encore autorisée par ce seul inventaire.

La page de sauvegardes permet maintenant de lister, créer et restaurer les backups Azahar de l'aventure. La restauration exige la fermeture de l'émulateur et une confirmation, refuse les archives mal formées et conserve une copie préalable ainsi que les fichiers déplacés pour récupération. Le service et le parcours d'interface ont été testés sur des données synthétiques ; les données `extdata`, une sauvegarde réelle créée en jeu et sa reprise restent à valider.

Un essai de lancement Azahar avec un chemin Windows étendu a démarré puis fermé le processus de validation, mais le journal utilisait encore des noms courts. Cet essai ne démontre donc pas une solution indépendante des alias courts ; il faut poursuivre la recherche sans déplacer les anciennes aventures.

Une extension locale de mGBA 0.10.5 expose la synchronisation RTC déjà fournie par le moteur ; sa modification source est conservée dans `packaging/windows/mgba-libretro-rtc.patch`. Un cœur distinct est utilisé pour ne pas rendre incompatibles les états créés avec le précédent cœur natif. Le parcours est activé pour Or, Argent et Cristal uniquement avec cette DLL épinglée ; une ancienne sauvegarde dont la taille n'est pas de 32 768 + 48 octets reste sur le parcours historique. Un test synthétique vérifie le temps écoulé et une réouverture ; les trois jeux personnels, sur des copies de validation, ont produit des images et de l'audio et rechargé leurs données de sauvegarde et d'horloge synthétiques. Rapport local : `runtime/v06-rtc-native-real-ae933a3bc8904d73ae493ccfffc2ed7b/report.json`. La sauvegarde en jeu et le comportement de l'horloge sur une partie réelle restent à valider. La DLL construite localement n'est pas distribuée ; sa reproduction et les obligations de licence restent à traiter. Les 107 tests ciblés des parcours mGBA, des sessions et des sauvegardes ont réussi.

Pour Rubis, Saphir et Émeraude, un cœur expérimental distinct expose les 16 octets RTC du moteur GBA et conserve le format mGBA de 131 072 + 16 octets. Les sauvegardes existantes de format différent restent sur le parcours historique. Sur des copies privées des trois jeux, les essais ont produit images et audio, rechargé une sauvegarde synthétique et créé puis repris un état ; les empreintes des maîtresses et des copies sont restées identiques. Rapport local : `runtime/v06-gba-rtc-real-bc63392c831d4c25bcec022aa17b115d/report.json`. La sauvegarde depuis le jeu et le comportement réel de l'horloge ne sont pas encore validés. La modification source est dans `packaging/windows/mgba-libretro-gba-rtc.patch` ; la DLL reste locale et non distribuée. Les 112 tests ciblés et les six tests d'interface mGBA/Azahar ont réussi.

Les nouveaux backups Azahar incluent aussi les fichiers du répertoire `extdata` privé de l'aventure lorsqu'il contient des fichiers. La restauration conserve les données précédentes dans le dossier de récupération et rétablit sauvegarde et données supplémentaires en cas d'échec d'installation. Les anciens backups sans ces fichiers conservent les données supplémentaires actuelles. Les répertoires `extdata` vides ne sont pas représentés ; le fonctionnement en jeu réel reste à vérifier. Les 29 tests ciblés des backups et de leur interface ont réussi.

La suite générale exécutée en parallèle des derniers changements a réussi : 2 863 tests et 7 ignorés, puis 54 et 2 tests de l'interface dans deux processus. Les modifications Azahar intervenues pendant cette suite ont été vérifiées séparément par les 29 tests ciblés ci-dessus. Après les essais sur copies, les services de bibliothèque ont revérifié les 9 maîtresses DS, 11 mGBA et 8 3DS : toutes correspondent à leurs entrées enregistrées.

L'examen de Project64 3.0.1 révèle que l'option `Check Running`, activée par défaut, peut proposer d'arrêter des processus portant le même nom ([source Project64](https://github.com/project64/project64/blob/2df3434/Source/Common/Util.cpp)). Un essai local sans jeu avec `Check Running=0` a ouvert puis fermé l'interface, mais ne démontre pas à lui seul l'isolation en présence d'autres instances ou le lancement d'une aventure. L'intégration doit garantir ces points avant activation. La provenance du ZIP téléchargé et les conditions de redistribution de ses plugins demandent encore une vérification complémentaire.

## Checklist unique de finalisation V0.6

- [ ] mGBA : valider en jeu les états et la RTC GBC/GBA, ainsi que les sauvegardes historiques de formats différents ; conserver le parcours historique tant que nécessaire et préparer la distribution des cœurs.
- [ ] Azahar : chemin long sans dépendance exclusive aux alias courts, tactile, commandes et paramètres ; sauvegardes, restauration et données supplémentaires à valider en jeu, y compris les répertoires supplémentaires vides.
- [ ] Project64 : adaptateur complet, isolation des instances et essais de rendu, commandes et sauvegardes.
- [ ] Dolphin, Cemu, Eden et Eden NX2 : adaptateurs, isolation et capacités réelles ; la compatibilité Switch 2 reste expérimentale et non validée.
- [ ] Distribution : inventorier les dépendances, notices et sources correspondantes ; produire et vérifier l'EXE et le ZIP sans données personnelles ni composants non autorisés.
- [ ] Terminer les essais en jeu, de reprise et de sauvegarde sur le matériel disponible, puis distinguer les fonctionnalités validées et expérimentales dans le rapport final.
