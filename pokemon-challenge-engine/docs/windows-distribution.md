# Distribution Windows

La [préparation de signature Windows](windows-signing.md) décrit le mode strict,
l'audit Authenticode et la recette sous Smart App Control. Aucun nouveau ZIP signé
ni succès de cette recette n'est acquis au 23 novembre 2026.

La distribution `onedir` lance `Pokemon-Challenge-Engine.exe` sans console et sans
Python installé par l'utilisateur. Le dossier `_internal` doit rester près de
l'EXE. L'icône géométrique est celle de l'application ; la version est issue de
`app.__version__`, sans modification automatique du numéro de version.
La version numérique courante est `0.5.0` ; l’interface indique explicitement
« en validation », sans présenter cette étape comme une validation achevée.

Le [rapport des 2–4 novembre 2026](v0.5-delivery-20261102.md) décrit une livraison
antérieure, conservée dans `runtime/windows-v05-20261104/`. Les chemins
`windows-v05-final-03` désignent également une livraison historique. Ces essais
ne valident pas l'EXE de la refonte actuelle : celui-ci doit être reconstruit,
contrôlé et essayé après extraction dans un dossier indépendant.
Le manifeste du ZIP inclut le SHA du code, l'état Git et les empreintes
des entrées de construction. Une modification des sources pendant le build
interrompt sa publication. Le ZIP contient les guides Markdown et sources PCE.

`packaging/windows/verify_windows_bundle.py --zip ARCHIVE --extract-to DOSSIER_NEUF
--report RAPPORT.json` vérifie toutes les empreintes, l'inventaire exact, les
manifestes de composants et l'absence de ROM, sauvegardes et préférences privées
avant extraction. Les save states `.ml1` et les sauvegardes `.sav.bak` sont
également exclus. Le répertoire d'extraction et le rapport doivent être nouveaux.

## Lancement du paquet préparé

1. Extraire entièrement `Pokemon-Challenge-Engine-0.5.0-windows-x64.zip`
   dans un dossier disponible hors ligne et inscriptible, hors du dossier
   temporaire Windows. Ne pas lancer l’EXE directement depuis l’archive.
2. Ouvrir `Pokemon-Challenge-Engine.exe` par double-clic. Conserver les dossiers
   `_internal` et `third-party` près de lui ; aucune installation Python ou Java
   supplémentaire n’est demandée par ce paquet.
3. Laisser la bibliothèque être vérifiée. Depuis **Mes parties**, choisir l'un des
   neuf jeux regroupés par génération, puis **Nouvelle partie**. Le formulaire garde ce jeu et demande
   seulement **Configuration** et **Nom de la partie**. **Créer la partie** prépare
   ses copies ; **Jouer** lance ensuite melonDS. **Mes parties** permet de reprendre
   les aventures existantes et **Challenges** gère les configurations réutilisables.
   Si un jeu manque, ouvrir **Paramètres → Bibliothèque de jeux**.
4. Le raccourci Bureau est facultatif : utiliser `Create-Desktop-Shortcut.vbs`.
   Les erreurs de l’application sont consignées dans `logs` du dossier de données.

**Accueil** présente l'application et les raccourcis. **Mes parties** contient
la bibliothèque visuelle : les illustrations géométriques sont dessinées localement,
sans jaquettes téléchargées. Chaque jeu ouvre sa propre liste d'aventures avec
nom, challenge, progression, recherche, tri et filtres locaux. Les commandes
**Jouer**, **Détails**, **Sauvegardes**, **Archiver** et **Supprimer** portent sur
l'aventure choisie. Archiver conserve les fichiers ; Supprimer affiche l'inventaire
et exige une confirmation. Les anciennes aventures hors catalogue restent accessibles.

**Sauvegardes** ouvre un inventaire intégré, également consultable pour une aventure
inactive : sauvegarde normale, backups de ce fichier précis et slots melonDS de
l'aventure. La consultation ne lance rien et ne change pas la partie active.
Pour sauvegarder ou restaurer depuis le gestionnaire existant, reprendre d'abord
l'aventure avec **Jouer**. Le lancement de melonDS sous Smart App Control reste
soumis à la disponibilité d'un binaire accepté par Windows ; ce développement
ne fournit aucune nouvelle signature reconnue.

Pour chaque nouvelle livraison, consigner son dossier, les SHA256, la révision
du code et les essais effectivement réalisés dans un rapport distinct. Le
[rapport de livraison des 2–4 novembre](v0.5-delivery-20261102.md) conserve les
preuves de ce lot historique. L’annexe
`Pokemon-Challenge-Engine-melonDS-dependency-sources.zip` doit accompagner le ZIP
principal lors d’une redistribution ; elle n’est pas nécessaire au lancement.

## Données personnelles

Les ressources `data` et `tools/randomizer` sont immuables. L'application
Python continue d'utiliser son dossier existant. L'EXE utilise par défaut
`%LOCALAPPDATA%/Pokemon-Challenge-Engine` pour les parties, les copies ROM,
sauvegardes, states, backups, profils, préférences et journaux tournants.
Une mise à jour de l'EXE ne remplace pas ce stockage.

La bibliothèque de ROM maîtresses reste toujours à
`%LOCALAPPDATA%\Pokemon-Challenge-Engine\library`, en développement, avec l'EXE
et en mode portable. Ni `--data-dir` ni le marqueur portable ne la déplacent.
Les neuf jeux déjà importés sont retrouvés sans réimportation. Chaque nouvelle
aventure vérifie le SHA-256 de sa maîtresse et prépare une copie indépendante ;
les transformations reçoivent uniquement une copie privée. Les archives dans
`roms sources`, les maîtresses et leur manifeste sont exclus des nettoyages,
constructions et distributions publiques.

`--data-dir` permet un chemin absolu explicite. Un dossier non inscriptible,
un lien/jonction ou une destination dans `_internal` produit une erreur ; aucun
repli silencieux vers un dossier vide ne masque les anciennes parties.

`Enable-Portable-Mode.vbs` crée facultativement `pce-portable.json` contenant
`{"schema_version":1}` près de l'EXE. Au prochain lancement, le stockage devient
`user-data` au même
emplacement. Les données précédentes restent conservées dans LOCALAPPDATA ;
leur reprise nécessite l’import explicite ci-dessous, sans migration automatique.
Le marqueur peut aussi être créé avec un éditeur de texte si les scripts VBS
sont désactivés par Windows. Le dossier portable doit être disponible hors ligne
et inscriptible. Lors des mises à jour, conserver `user-data` et le marqueur.

L'action **Paramètres → Données et sauvegardes → Importer une ancienne installation…** affiche le nombre
de parties, modèles et préférences avant confirmation. Sélectionner le dossier
de données affiché dans les paramètres de l’ancienne application : pour la
version Python, il s’agit normalement de `pokemon-challenge-engine/`, qui
contient `runs` et `profiles`, plutôt que de la racine du dépôt. Il copie vers
un staging
local, vérifie les empreintes et la stabilité des sources, puis publie les
dossiers nouveaux sous le verrou de parties. Toute collision est refusée ; les
préférences déjà présentes sont conservées. Une erreur pendant la publication
peut laisser les dossiers déjà importés, sans remplacer les originaux. Le message
d'erreur ne prétend donc pas annuler une publication déjà accomplie.

Les environnements DeSmuME `play` et melonDS `play-melonds` actifs sont
relocalisés dans leurs copies : chemins ROM/sauvegarde/states/backups,
INI ou TOML et clé de recherche des backups. Les fichiers de provenance,
l'historique et un ancien environnement DeSmuME conservé après migration ne sont
pas réécrits. Les sources, ROM externes et sauvegardes originales ne sont
jamais modifiées. Fermer l'ancien PCE et les émulateurs avant l'import, puis
redémarrer la nouvelle application.

Cette conservation des formats historiques ne réactive pas DeSmuME. Avant de
jouer une ancienne partie, sa [migration explicite vers melonDS](melonds-migration.md)
copie la ROM et convertit une sauvegarde batterie Gen V reconnue ; ses anciens
save states sont conservés sans conversion. L'import d'une sauvegarde seule
dispose de l'action **Importer une sauvegarde de jeu…** dans le même onglet.
Gen IV reste limité aux nouvelles parties classiques, sans import de sauvegarde
ni suivi d'équipe ou transformation Gen V.

**Déplacement d'un dossier portable existant :** les chemins de parties sont
absolus ; déplacer `user-data` seul ne les répare pas automatiquement.
Démarrer PCE avec un dossier de données neuf (`--data-dir`), puis utiliser
**Paramètres → Données et sauvegardes → Importer une ancienne installation…** pour importer le dossier
déplacé. L'ancien emplacement n'a pas besoin d'exister : son ancrage est déduit
uniquement des chemins cohérents `runs/<UUID>/play` ou `play-melonds`, puis
vérifié avec les manifestes, identités et empreintes des fichiers copiés.
Aucune ROM ni sauvegarde n'est ouverte à son ancien chemin. Un espace non
reconnu, des chemins mélangés ou externes, une empreinte modifiée ou une
sauvegarde attendue absente interrompent l'import avant publication. Le dossier
déplacé reste intact ; une collision dans la destination n'est jamais écrasée.

L'import utilise le préfixe Unicode Windows uniquement dans son dossier temporaire,
pour limiter les problèmes de longueur lors de la copie de dispositions anciennes.
Les chemins enregistrés et transmis à melonDS restent ordinaires.
Aucun réglage du registre n'est modifié. Voir la
[documentation Microsoft des chemins longs](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation).

## Construction reproductible

Depuis la racine du dépôt, avec un Python Windows existant :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pokemon-challenge-engine\packaging\windows\requirements-build.txt
.\.venv\Scripts\python.exe pokemon-challenge-engine\packaging\windows\fetch_qt_sources.py --output runtime\qt-sources
.\.venv\Scripts\python.exe pokemon-challenge-engine\packaging\windows\build_windows.py --output runtime\windows-build --qt-sources runtime\qt-sources --component CHEMIN_COMPOSANT_MELONDS_VERIFIE --component CHEMIN_COMPOSANT_RANDOMIZER_VERIFIE
```

Remplacer les deux chemins de composants par les dossiers préparés et vérifiés
selon la section ci-dessous. Le composant melonDS est nécessaire pour jouer.

Le dossier de sortie doit être nouveau. Le script refuse de supprimer ou
d'écraser un ancien build. Il produit l'EXE, le ZIP, son SHA256 et un inventaire
SHA256 des fichiers avec les versions des dépendances. La recette fixe
PyInstaller 6.22.3, ses dépendances et PySide6 6.11.2. Le contrôle initial a
utilisé CPython 3.13.7 x64. Il ne promet pas des octets identiques entre deux
versions de Python ou de Windows.

Seuls les catalogues JSON, les icônes SVG, les sources Java et notices attendues sont embarqués
comme ressources applicatives ; les scripts Lua historiques ont été retirés.
Les composants explicitement fournis sont vérifiés séparément. Les outils locaux
non déclarés, configurations personnelles, ROM et sauvegardes sont exclus.
Les sources applicatives et documents imbriqués suivent l'inventaire enregistré,
avec contrôle des empreintes et refus des fichiers personnels avant copie.
L'analyse de bibliothèques Windows vient du runtime Python et des wheels
officiels ; aucun dossier d'émulateur de l'utilisateur n'est parcouru.

Les modules Qt inutilisés PDF/Quick/VirtualKeyboard sont exclus en retirant leurs
plugins optionnels. Le build bloque si un module Qt supplémentaire n'a pas de
source correspondante dans le périmètre déclaré. Les archives sources officielles
Qt Base, SVG, Image Formats, Translations et PySide/Shiboken sont livrées avec les
notices, leurs URL et SHA256 vérifiés sur le serveur Qt. Les bibliothèques restent
dynamiques et remplaçables ; les sources PCE et la recette sont aussi incluses.

Sources primaires : [PyInstaller onedir et windowed](https://pyinstaller.org/en/stable/usage.html),
[chemins à l'exécution](https://pyinstaller.org/en/stable/runtime-information.html),
[licences Qt](https://doc.qt.io/qt-6/licensing.html),
[sources Qt 6.11.2](https://download.qt.io/official_releases/qt/6.11/6.11.2/submodules/),
[sources PySide 6.11.2](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.2-src/).

## Composants tiers vérifiés

Ajouter `--component CHEMIN` à la construction pour inclure un composant déjà
compilé et vérifié. Il est copié dans `third-party/<name>` près de l'EXE, avec son
manifeste. Le composant melonDS utilise `name: "melonDS"` ; son chemin est donc
`resolve_app_paths().installation / "third-party" / "melonDS"`.
melonDS est l'unique moteur utilisé. Si son composant est absent ou invalide,
le lancement est refusé ; aucun autre émulateur n'est sélectionné en repli.
Les anciennes données et profils restent conservés. Les sources du composant
d'affichage intégré et ses limites sont décrites dans [melonds-display.md](melonds-display.md).

`component-manifest.json` doit contenir `name`, `version`, `source_url` HTTPS,
`license_file` et `files` (chemins relatifs POSIX associés à leur SHA256). Les
fichiers non listés sont exclus. Traversées, liens, empreintes incorrectes,
licence absente et extensions ROM/sauvegarde/firmware sont refusés. Les empreintes
prouvent la concordance avec ce manifeste ; la validation du composant et de sa
provenance doit avoir lieu avant sa remise au builder.

Les dépendances de melonDS conservent leurs notices et sources correspondantes.
`fetch_msys_sources.py` récupère les archives sources exactes publiées par MSYS2
et vérifie leurs signatures avec le keyring local pacman. `--curl` peut utiliser
le curl Windows existant lorsque le magasin de certificats Python échoue ; TLS
reste vérifié. Les sources peuvent être distribuées dans une annexe clairement
identifiée avec le paquet melonDS. Aucune installation système n'est effectuée.

L'annexe de dépendances préparée pour la livraison des 2–4 novembre 2026 est
`runtime/Pokemon-Challenge-Engine-melonDS-dependency-sources.zip`
(SHA256 `e7f2937a5908e05d87e1ec3c46386a1b36622f9e30472a322132e3230643082c`).
La joindre à côté du ZIP principal dans la livraison et les redistributions qui
incluent melonDS. Ses 14 sources exactes, signatures et notices complémentaires
sont inventoriées dans son README et ses manifestes. L'annexe est indépendante
du manifeste runtime immuable de melonDS ; elle n'est pas copiée dans les parties.
Avant réutilisation, vérifier que ses versions correspondent aux dépendances du
nouveau composant. Les sources modifiées de melonDS doivent aussi correspondre
au binaire distribué ; les anciennes preuves ne suffisent pas à cette vérification.

Le composant Randomizer peut être préparé par
`packaging/windows/prepare_randomizer_component.py --output DOSSIER_NEUF --cache DOSSIER_CACHE --curl CHEMIN_CURL --zx-jar CHEMIN_JAR_ZX`.
Le script télécharge Eclipse Temurin OpenJDK **21.0.12.1+1** Windows x64 et ses
sources complètes depuis la release officielle Adoptium, vérifie leurs SHA256
publiés et inclut le JAR ZX officiel **4.6.1** uniquement si son empreinte est
exacte. Les sources ZX du commit fixé sont également embarquées. Il lance le JDK
avec PATH Windows uniquement et contrôle la version et `jdk.compiler`.
Il ne modifie ni JAVA_HOME, ni PATH, ni le registre, et n'installe rien globalement.

Passer ce dossier au builder avec un second `--component` l'installe dans
`third-party/randomizer`. Les outils sont alors trouvés automatiquement, y compris
par la préparation ROM lorsqu'aucune configuration locale n'existe. Une
configuration utilisateur existante, même invalide, est conservée sans substitution.
Les anciens fichiers ne sont pas réécrits pour pointer vers le JDK livré.
Sans ce composant, l'installation explicite d'un JDK 11+ et du JAR reste disponible.
Aucun Oracle JDK local ni firmware Nintendo n'est collecté.

Références : [licence et redistribution Temurin](https://adoptium.net/docs/faq/),
[release exacte](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.12.1%2B1).

## Vérification de l'EXE

```powershell
.\.venv\Scripts\python.exe pokemon-challenge-engine\packaging\windows\check_executable.py --exe runtime\windows-build\dist\Pokemon-Challenge-Engine\Pokemon-Challenge-Engine.exe --output runtime\exe-check
```

Le pilote démarre deux fois le véritable EXE depuis un dossier TEMP neuf hors du
dépôt, avec PATH limité à Windows et sans PYTHONPATH, PYTHONHOME ni environnement
virtuel. Il utilise des données de contrôle neuves dans un chemin avec espaces
et accents. Il vérifie la fenêtre Qt, la navigation, les catalogues et ressources,
la configuration, puis la même identité de partie et les trois badges synthétiques
après redémarrage. Il produit deux captures et des rapports JSON.

Ce pilote de contrôle n'émule pas un jeu, n'utilise aucune ROM personnelle
et ne constitue pas un essai sur une installation Windows vierge. Son mode
`--self-test` utilise une bibliothèque isolée dans le dossier de contrôle.
La découverte de la bibliothèque permanente et la reprise réelle doivent être
vérifiées séparément, avec des aventures de validation et un contrôle des
empreintes des sources, maîtresses et manifeste avant/après.

### Preuves historiques — octobre et 2–4 novembre 2026

Les résultats suivants concernent les paquets antérieurs à la refonte. Le paquet 03
a aussi été lancé deux fois sans argument avec un marqueur portable : `user-data`
et son journal persistent entre les fermetures normales, sans modifier les
fichiers distribués. L'activation par VBS, le raccourci Bureau et un déplacement
après une aventure n'ont pas été vérifiés. Les tests synthétiques d'import et
les essais de Blanc dans le véritable EXE sont détaillés séparément dans le
[rapport V0.5](v0.5-melonds-validation.md).

Le lot du 4 novembre est construit depuis le commit propre
`6128e490287db72d26ec1c76727f1d60a776c269`. Sa vérification contrôle les
1 190 fichiers distribués, dont les manifestes des composants melonDS et
Randomizer, et les 194 entrées sources de l'application. Les deux lancements
isolés de l'EXE extrait réussissent. Un essai réel distinct sur une copie
indépendante de Blanc FR0 vérifie le lancement de melonDS, l'équipe et la
Route 1, la confirmation du réglage x2, une sauvegarde depuis le menu Pokémon,
puis la reprise de la même aventure après fermeture des deux programmes.
Les empreintes et la portée de ces contrôles figurent dans le
[rapport de livraison](v0.5-delivery-20261102.md).


## Essais complémentaires après remise

Sur la machine qui utilisera le ZIP, commencer par le double-clic, la détection
du jeu possédé et la reprise d’une partie importée explicitement. Vérifier le
nom de l’aventure, ses règles, les espèces, niveaux et PV ; sauvegarder dans le
menu Pokémon avant de fermer le jeu, puis reprendre la même partie.

Pour compléter la validation Randomizer, les évolutions déclenchées et les objets
utilisés dans le jeu restent à essayer sur une aventure indépendante. Les
contrôles des autres challenges doivent être comparés aux capacités annoncées
dans **Détails → Règles** : une information indisponible ne doit pas devenir une
violation supposée. Le patch shiny expérimental est limité à Blanc FR0 reconnu,
avec herbe normale vérifiée ; les autres catégories ne sont pas validées. Étendre les
essais à d’autres jeux seulement après identification de leur version/révision.
Les résultats vérifiés sur Blanc ne sont pas une validation universelle.
