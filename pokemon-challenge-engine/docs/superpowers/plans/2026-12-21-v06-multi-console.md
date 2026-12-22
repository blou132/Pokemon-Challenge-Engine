# V0.6 — Infrastructure multi-console

**Objectif :** ajouter les consoles et émulateurs demandés sans dégrader les aventures existantes.

**Architecture :** catalogue distinct des capacités techniques, registre de fournisseurs et adaptateurs par console. Le lancement et les fichiers d'une aventure restent isolés ; toute capacité non testée reste indisponible. Le stockage existant et ses neuf maîtresses ne sont pas migrés ni réimportés.

**Contraintes :** pas de modification des protections Windows ; aucun secret, jeu, firmware ou sauvegarde dans Git ou les distributions ; aucune affirmation de compatibilité sans validation réelle ; pas de nouveau mod ; pas de fusion dans main.

## Étapes

- [x] Synchroniser les commits V0.5 et créer la branche dédiée.
- [ ] Recenser les versions officielles, leurs licences et la provenance des binaires ; traiter Eden NX2 comme projet expérimental distinct. Sept archives sont téléchargées et inventoriées, mais les licences des dépendances et la provenance de plusieurs empreintes restent à vérifier : [relevé](../../v06-emulators-sources-2026-12-21.md).
- [x] Définir un registre des consoles et fournisseurs, avec état d'intégration ; tests sans exécution d'émulateur.
- [x] Étendre le catalogue principal et les dérivés représentatifs avec identification des sorties futures et de l'indisponibilité effective. La version Verte japonaise est incluse en plus des 40 titres, ainsi que l'édition Switch 2 de Z-A.
- [ ] Généraliser l'identification et l'import sécurisé des formats non chiffrés sans altérer la bibliothèque actuelle ; refuser les formats non identifiés. Un inventaire en lecture seule distingue candidats DS/GBA, fichiers invalides et formats non pris en charge ; il n'importe rien et l'en-tête n'authentifie pas une ROM.
- [ ] Définir les interfaces des adaptateurs et la sélection automatique, avec isolation des fichiers et erreurs explicites.
- [ ] Intégrer et vérifier chaque fournisseur, sa distribution, son affichage intégré, ses entrées et les sauvegardes ; ne pas assimiler un téléchargement à une intégration fonctionnelle.
- [ ] Tester les cas de migration, compatibilité, interface et conservation ; construire l'EXE et vérifier le ZIP hors données privées.

## Points connus

Le 21 décembre 2026 la valeur Windows de Smart App Control était `0` et l'utilisateur a confirmé que la protection était désactivée ; aucun réglage n'a été changé. Ne pas traiter la signature des binaires ou leur acceptation par Smart App Control comme acquises. Les jeux Pokémon Vents et Pokémon Vagues sont annoncés pour 2027 sur Switch 2 et ne sont pas disponibles.

Les conteneurs ou données protégés ne doivent pas être reconnus par des déductions hasardeuses : ne jamais inclure ni extraire de clés ou de firmware. Les formats non pris en charge doivent produire un diagnostic explicite.

## Vérification intermédiaire du 21 décembre 2026

Le lancement général de 2 711 tests a été interrompu pendant la restauration du thème Qt après plus de 90 secondes ; il ne constitue donc pas une suite complète réussie. Avant cette interruption, les 2 198 tests précédant `test_runs_ui.py` ont produit 2 191 réussites, six tests ignorés et un échec. Ce dernier comptait aussi les nouveaux dérivés DS : son périmètre a été corrigé et le test relancé avec succès. Les 50 tests de `test_runs_ui.py` et les 463 tests suivants ont ensuite réussi dans des processus séparés. Les tests de découverte ajoutés depuis la collecte initiale ont aussi été exécutés séparément ; les essais de liens symboliques sont ignorés faute de pouvoir les créer sur cette machine. Une exécution générale unique reste à vérifier.

La découverte multi-console reste une API interne non connectée à l'interface. Une bibliothèque GBA séparée et une préparation d'aventure classique ont été ajoutées et testées sur des fichiers synthétiques : maîtresses immuables par empreinte, révisions distinctes, copie privée et dossiers de sauvegarde indépendants. Elles ne sont pas encore reliées à l'import automatique, à la création dans l'application ou à mGBA. L'en-tête donne un candidat, pas une preuve d'authenticité. Aucun nouvel émulateur n'est intégré ou vérifié en fonctionnement, et aucun EXE ou ZIP V0.6 n'a été livré. Les archives et les exécutables inspectés restent en préparation, hors distribution.

L'import GBA par dossier signale les erreurs fichier par fichier et ne touche pas aux fichiers DS. Il n'a pas été lancé sur le dossier personnel que l'utilisateur est en train de compléter : la détection d'un fichier en cours de copie reste à fiabiliser avant son déclenchement automatique. La préparation GBA ne lance aucun émulateur et ne constitue pas encore une validation de sauvegarde ou de reprise.

## Reprise mGBA du 21 décembre 2026

Depuis ces premiers constats, l'import manuel GB/GBC/GBA, la création d'une aventure classique isolée et son lancement mGBA intégré ont été reliés à l'interface. L'accès concurrent à une même aventure est refusé et une fermeture normale déclenche un backup de la sauvegarde ; la durée de session est enregistrée sans inventer de progression de jeu. L'inventaire des états mGBA est en lecture seule. La détection par en-tête reste provisoire et les révisions ambiguës ne sont pas choisies silencieusement.

Des essais Windows avec des cartouches synthétiques GB, GBC et GBA ont exercé deux lancements et la reprise de leur sauvegarde ; les contrôles de chemin ont confirmé que leurs sources et maîtresses synthétiques n'avaient pas changé. Un test synthétique GBA a également transmis une touche au rendu intégré. Il ne s'agit pas d'une validation avec des jeux Pokémon, d'une manette physique ni d'une validation visuelle complète. La création et la restauration des états, la configuration des commandes, l'import automatique sûr des fichiers en cours de copie et la distribution restent à terminer. Les tests avec les ROM personnelles attendent leur disponibilité.

Le binaire mGBA téléchargé n'est pas signé Authenticode. Smart App Control était désactivé selon la confirmation de l'utilisateur et aucun réglage n'a été modifié ; aucune compatibilité avec une protection active n'a été démontrée. L'audit complet des licences et de la provenance indépendante des empreintes reste nécessaire avant toute distribution. Azahar et les émulateurs suivants ne sont pas encore intégrés fonctionnellement. Aucun EXE V0.6 n'a été produit.

La page Sauvegardes permet désormais de créer un backup manuel mGBA et de restaurer un backup de la même aventure après confirmation. Les opérations utilisent le verrou de session et refusent un processus actif ou un état de processus indéterminé ; la restauration crée une copie de sécurité préalable. Les tests utilisent uniquement des sauvegardes synthétiques. Cette fonction ne valide pas encore la création ou le chargement des états de l'émulateur.

L'import automatique GB/GBC/GBA observe les dossiers sources configurés, attend au moins une minute de stabilité et utilise sous Windows une ouverture interdisant les écritures pendant la lecture et la copie. Il contrôle la taille GB/GBC indiquée par l'en-tête et, pour GBA, accepte seulement les tailles retenues par jeu et région ; les autres restent disponibles à l'import manuel. Les en-têtes et la taille ne prouvent pas l'authenticité ni l'intégralité d'un fichier préalloué : l'identification reste provisoire. Cette fonction a été vérifiée uniquement sur des fichiers synthétiques, sans lancer l'import sur les dossiers personnels en cours de remplissage.

Un essai mGBA isolé avec une cartouche synthétique n'a produit aucun état lorsque les raccourcis ont été envoyés par messages Windows à la fenêtre principale ou au rendu intégré ; aucun raccourci de state n'est donc annoncé comme fonctionnel. La configuration des commandes natives reste également inaccessible depuis la vue intégrée. Poursuivre les autres intégrations sans considérer ces points comme résolus.

Un extracteur ZIP commun vérifie l'empreinte épinglée, les chemins et les collisions avant de créer un dossier et refuse tout remplacement. Les archives Azahar, Project64, Cemu, Eden et Eden NX2 ont été extraites pour développement ; seule l'empreinte d'Azahar a été comparée à une valeur publiée indépendamment. Dolphin reste dans son archive 7z. Les licences et sources des dépendances restent à réunir avant redistribution. Les tests de l'extracteur utilisent des archives synthétiques.

L'exécutable Azahar extrait dans un répertoire temporaire dédié, avec un dossier utilisateur local créé avant son lancement, a répondu à `--help` avec le code 0. Aucun jeu n'a été chargé : ce contrôle ne démontre ni intégration graphique, ni commandes, ni sauvegardes. Le verrou de session est maintenant un composant commun ; mGBA conserve le nom de son verrou existant pour rester compatible avec les versions précédentes.

## Reprise multi-console du 22 décembre 2026

Une bibliothèque distincte permet l'import manuel de fichiers des autres consoles en indiquant le jeu ; cette sélection ne vérifie ni l'identité ni la révision. Les fichiers sources restent inchangés, les maîtresses sont conservées séparément et les nouvelles aventures classiques reçoivent une copie vérifiée. L'import automatique et l'identification des autres consoles restent à réaliser.

Azahar dispose d'une intégration expérimentale : sa distribution est vérifiée par un inventaire d'empreintes et copiée dans l'aventure, avec son propre dossier utilisateur. Un essai réel du processus sur un fichier 3DS synthétique invalide a vérifié l'intégration de sa fenêtre dans PCE et son retour après fermeture normale. Aucun jeu 3DS, commande, sauvegarde ou reprise n'a été validé. Les boîtes de dialogue natives peuvent demander une intervention. Les états et la gestion des sauvegardes Azahar restent à réaliser ; les autres nouveaux émulateurs restent à intégrer. Aucun EXE ou ZIP V0.6 n'a été produit.

Le [code officiel de Project64](https://github.com/project64/project64/blob/develop/Source/Project64-core/AppInit.cpp) contient une option de vérification d'instance susceptible de terminer une instance existante. Avant tout lancement, il faut vérifier le comportement et la configuration du binaire exact sans exposer une partie personnelle. Le [projet Dolphin](https://wiki.dolphin-emu.org/forum/Controlling%20the%20Global%20User%20Directory%E2%80%8E/embed) et les [versions officielles de Cemu](https://github.com/cemu-project/Cemu/releases) documentent des modes de répertoire utilisateur séparé ; ces indications ne constituent pas une validation des sauvegardes dans PCE.

L'examen du code source de la version Project64 `3.0.1-5664-2df3434` précise que `Check Running` vaut vrai par défaut et que la terminaison est proposée par une boîte de confirmation ; il ne s'agit pas d'une terminaison automatique sans confirmation. Le réglage et les chemins de sauvegarde devront être contrôlés pour chaque aventure avant activation, sans modifier la configuration personnelle de Project64.

## Réévaluation des moteurs et inventaire du 22 décembre 2026

Le [code mCore 0.10.5](https://github.com/mgba-emu/mgba/blob/0.10.5/include/mgba/core/core.h) expose images, touches, sauvegardes, états et accès mémoire, mais sa structure C dépend de la configuration de compilation ; la reproduire directement avec `ctypes` serait fragile. L'[interface Libretro](https://docs.libretro.com/development/cores/developing-cores/) fournit des callbacks et la sérialisation sans piloter une fenêtre externe. Elle exige toutefois de développer et valider le rendu, l'audio, les entrées, la cadence et la persistance dans PCE ; elle n'est pas une preuve de compatibilité des anciennes sauvegardes.

Architecture visée : un adaptateur annonce séparément ses capacités de rendu, entrées, sauvegarde classique, états et lecture mémoire, avec des opérations explicitement indisponibles lorsqu'elles ne sont pas prouvées. Les opérations sensibles restent attachées à une seule aventure verrouillée ; le moteur reçoit uniquement sa copie de jeu et ses répertoires. Une intégration native peut fonctionner dans un processus isolé avec communication locale structurée pour protéger l'interface et les données en cas d'erreur native. Les autres émulateurs conservent leurs propres mécanismes lorsque Libretro ou une interface native adaptée n'existe pas. La lecture mémoire ne crée aucun challenge.

Le code source mGBA 0.10.5 récupéré depuis l'archive officielle a été compilé localement en DLL Libretro de développement. Sur une cartouche GB synthétique, un banc d'essai isolé a reçu 20 images et exécuté `retro_serialize` puis `retro_unserialize` avec succès. Ce banc ne valide ni le son, ni les entrées, ni la persistance des sauvegardes, ni l'interface PCE. `retro_get_memory_data(2)` n'expose pas directement la RAM système dans cette version : les descriptions de mémoire et leurs durées de validité devront être étudiées, sans supposer un accès générique. L'archive source et la compilation restent locales ; leur empreinte calculée localement ne constitue pas une signature indépendante.

L'import automatique mGBA accepte maintenant une archive ZIP stable contenant exclusivement une cartouche, y compris dans le sous-dossier `mgba`, et refuse les autres contenus. Une marque TorrentZip reconnue est acceptée uniquement par cet import ; le contrôle CRC du membre est effectué par la lecture ZIP. L'en-tête français de Pokémon Jaune est reconnu à titre indicatif. Les onze archives mGBA ont été importées ou retrouvées, avec empreintes des sources inchangées avant/après ; les onze maîtresses mGBA et les neuf maîtresses DS ont été vérifiées. Ces contrôles ne prouvent pas l'authenticité des jeux.

Les huit archives `azahar` annoncent chacune un fichier `.3ds` : contenu complet, intégrité et compatibilité restent à vérifier. Les trois archives `eden` contiennent des exécutables et aucun fichier `.nsp` ou `.xci` dans leur table ; elles ne sont ni exécutées ni importées. L'import automatique des archives 3DS et des futurs dossiers des autres émulateurs reste à développer. La synchronisation GitHub a échoué sur une erreur de connexion ; aucun push n'a été confirmé à ce stade.
