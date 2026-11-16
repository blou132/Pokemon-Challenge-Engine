# Pokémon Challenge Engine — Refonte complète de l'interface et nettoyage du projet

## Contexte

Dépôt : https://github.com/blou132/Pokemon-Challenge-Engine

Branche : `feat/melonds-integration`

SHA de référence vérifié : `124393007419590888df3238d94372ca05efb653`

Nous avons examiné l'application Windows V0.5 écran par écran.

Je souhaite maintenant effectuer une refonte générale de son interface, simplifier son fonctionnement et nettoyer le code devenu obsolète.

**L'objectif n'est pas de recommencer l'application, mais de conserver ses fonctionnalités existantes avec une interface beaucoup plus propre, moderne et intuitive.**

Ne pas fusionner dans `main` avant validation.

---

## 1. Architecture générale : melonDS uniquement

Je veux supprimer totalement DeSmuME du fonctionnement de l'application finale.

**melonDS devient l'unique émulateur Nintendo DS de Pokémon Challenge Engine.**

Supprimer du produit :

- Le choix DeSmuME lors de la création d'une partie.
- Le menu Connexion DeSmuME.
- Les paramètres DeSmuME et RetroBat devenus obsolètes.
- Les anciens lanceurs DeSmuME.
- Les passerelles Lua DeSmuME.
- Les dépendances exclusivement utilisées par DeSmuME.
- Le code mort associé.
- Les anciens messages et diagnostics qui supposent que RetroBat est obligatoire.

Vérifier précisément les références avant suppression pour ne pas casser d'autres fonctionnalités.

Les anciennes parties doivent pouvoir être préservées et, lorsque leurs formats le permettent, migrées vers melonDS à l'aide d'un mécanisme compatible. Cette migration ne doit pas imposer de conserver DeSmuME dans l'application principale.

Ne supprimer aucun fichier utilisateur, ancienne ROM, sauvegarde ou backup.

Ne pas désinstaller DeSmuME du système Windows.

## 2. Nouveau menu latéral

Je veux un menu principal organisé ainsi :

1. **Accueil**
2. **Mes parties**
3. **Challenges**
4. **Règles**
5. **Paramètres**

Supprimer du menu latéral :

- Connexion melonDS.
- Mode Jeu.

La connexion à melonDS est une fonctionnalité interne, pas une rubrique principale.

Le Mode Jeu doit être accessible depuis une aventure en cliquant sur **Jouer** ou **Reprendre**.

Ajouter un véritable espace **Challenges** pour créer, modifier, enregistrer et supprimer des configurations réutilisables.

Conserver le catalogue **Règles** comme espace explicatif indépendant.

## 3. Refonte de l'Accueil

L'Accueil doit devenir un écran clair permettant de choisir rapidement un jeu.

Conserver les neuf jeux :

**Génération IV**
- Pokémon Diamant.
- Pokémon Perle.
- Pokémon Platine.
- Pokémon HeartGold.
- Pokémon SoulSilver.

**Génération V**
- Pokémon Noir.
- Pokémon Blanc.
- Pokémon Noir 2.
- Pokémon Blanc 2.

Améliorations :

- Regrouper les cartes par génération.
- Présentation plus compacte et visuelle.
- Supprimer les répétitions « Prêt ».
- Éviter les longs paragraphes techniques.
- Afficher les fonctions réellement disponibles pour chaque jeu.
- Conserver les boutons permettant de préparer une partie.
- Garder une interface adaptée à différentes résolutions.

Les fonctionnalités Gen IV non disponibles doivent rester clairement identifiées, mais ne doivent pas surcharger chaque carte de plusieurs lignes d'avertissements.

### Correction du choix de jeu

Actuellement, lorsque je clique sur **Préparer une partie** depuis la carte Pokémon Noir, la fenêtre me propose encore de choisir un autre jeu.

Je ne veux plus ce fonctionnement.

Exemple attendu :

**Accueil → Pokémon Noir → Préparer une partie**

Le formulaire doit déjà connaître le jeu choisi et ne pas demander de le sélectionner une seconde fois.

Le jeu reste fixé pendant cette création. Pour changer de jeu, il faut revenir à l'Accueil.

## 4. Nouvelle partie : formulaire simplifié

Je ne veux plus d'une grande fenêtre Windows séparée pour créer une partie.

Je souhaite que l'écran de création soit intégré à la fenêtre principale PCE, avec une navigation cohérente.

Une fois le jeu choisi, conserver uniquement les deux champs essentiels :

**Configuration**
- Partie classique.
- Challenge déjà créé.

**Nom de la partie**
- Nom proposé automatiquement, mais modifiable.

Le reste doit être automatique :

- Jeu déjà sélectionné.
- Émulateur melonDS.
- ROM maîtresse automatiquement identifiée.
- Duplication de la ROM.
- Nouvelle sauvegarde indépendante.
- Dossiers de partie.
- Paramètres de lancement.

Une importation d'ancienne sauvegarde doit rester possible par un parcours spécifique, sans encombrer le formulaire normal.

Prévoir un bouton **Créer la partie**, puis permettre de cliquer sur **Jouer**.

Ne pas afficher de longs blocs techniques dans ce formulaire. Les détails et éventuelles incompatibilités restent accessibles séparément.

## 5. Nouvelle section Challenges

Créer une rubrique indépendante dans le menu principal : **Challenges**.

Elle remplace l'organisation actuelle « Modèles de challenge » située dans Mes parties.

Elle doit permettre :

- Créer un challenge.
- Choisir un jeu compatible.
- Sélectionner un préréglage.
- Choisir une ou plusieurs règles.
- Personnaliser les paramètres.
- Configurer le Randomizer.
- Configurer Monotype.
- Configurer Shiny Only.
- Définir ou générer une seed.
- Prévisualiser les règles et leurs dépendances.
- Enregistrer le challenge.
- Modifier, dupliquer et supprimer un modèle.
- Utiliser ce challenge pour créer une nouvelle aventure.

Préserver les modèles déjà enregistrés et les rendre visibles dans la nouvelle rubrique.

### Simplifier la configuration des challenges

L'éditeur actuel est trop long : il mélange les règles, les outils Randomizer et les informations techniques.

Organiser plutôt le parcours en étapes :

1. Choisir le jeu.
2. Choisir les règles.
3. Personnaliser leurs options.
4. Vérifier le résumé.
5. Enregistrer le challenge.

Remplacer le grand tableau actuel par des éléments plus lisibles : cartes de règles, sections repliables et paramètres contextuels.

Afficher uniquement les options utiles aux règles sélectionnées.

### Randomizer et Monotype

Conserver tous les paramètres existants.

Les chemins Java, JDK et ZX ne doivent plus apparaître au milieu des options de gameplay lorsque les composants sont déjà intégrés et vérifiés dans l'application.

Déplacer leur configuration vers les paramètres avancés ou les diagnostics techniques.

Les paramètres de jeu doivent rester compréhensibles sans connaissances techniques.

Conserver :
- La seed reproductible.
- Les options Randomizer indépendantes.
- Les restrictions sur les légendaires.
- Les évolutions randomisées.
- Les rencontres et dresseurs randomisés.
- Les starters Monotype.
- Les types Souple, Strict et Pur.
- Les compatibilités entre règles.
- Les vérifications réelles des modifications de ROM.

## 6. Refonte de Mes parties

**Mes parties doit servir uniquement à gérer les aventures enregistrées.**

Supprimer le bouton « Modèles de challenge », puisque les modèles seront désormais dans Challenges.

Conserver :

- Les parties créées.
- Les informations de progression.
- Les filtres et la recherche.
- Les badges et Pokémon observés.
- Le temps de jeu.
- Les sauvegardes et backups.
- Les règles actives.
- Les actions Reprendre, Jouer, Archiver et Supprimer.

Rendre les cartes plus lisibles.

### Installation et jeux disponibles

L'encadré affichant neuf fois « Jeu prêt » prend trop de place.

Le remplacer par un résumé discret :

« 9 jeux disponibles — melonDS prêt ».

Un clic doit permettre d'accéder à la bibliothèque ou aux diagnostics.

Ne pas afficher un problème d'installation lorsqu'aucun problème n'existe.

## 7. Catalogue des règles

La présentation générale du catalogue actuel me convient.

Je veux cependant les améliorations suivantes.

### Supprimer le sélecteur de jeu

Le menu déroulant en haut à droite proposant Noir, Blanc, Noir 2 et Blanc 2 doit disparaître du catalogue.

À terme, les quinze règles devront être adaptées à tous les jeux.

Cela ne doit pas conduire à afficher une fonctionnalité comme compatible avant son implémentation réelle : les vérifications de compatibilité doivent toujours s'appliquer au moment de créer un challenge.

### Ajouter des filtres par catégorie

Ajouter un filtre permettant d'afficher seulement les règles d'une catégorie :

- Toutes.
- Aventure.
- Équipe.
- Capture.
- Combat.
- Progression.
- Exploration.
- Variation.

Conserver également la recherche par nom.

### Réduire les répétitions

Supprimer des cartes la phrase répétitive :

« Configuration et suivi disponible selon le jeu ».

Conserver :
- Nom de la règle.
- Description.
- Catégorie.
- Difficulté.
- Dépendances éventuelles.

Les limitations de fonctionnement doivent rester consultables dans une fiche détaillée, sans surcharger les cartes.

## 8. Paramètres : grand nettoyage

Supprimer des paramètres principaux les éléments historiques qui ne servent plus :

- RetroBat.
- DeSmuME.
- Choix manuel des quatre anciennes ROM Gen V.
- Ancien dossier de sauvegardes DeSmuME.
- Chemins techniques déjà résolus automatiquement.

Organiser les paramètres autour de sections claires :

**Bibliothèque de jeux**
- Neuf ROM maîtresses.
- Vérification d'intégrité.
- Import local.
- Gestion des jeux.

**melonDS**
- Graphismes.
- Disposition des écrans.
- Clavier.
- Manette.
- Vitesse.
- Save states.
- Diagnostics.

**Données et sauvegardes**
- Dossiers personnels.
- Import des anciennes parties.
- Backups.
- Stockage.

**Paramètres avancés**
- Diagnostics.
- Outils Randomizer.
- Journaux.
- Informations techniques.

Les réglages hérités ne doivent pas rester visibles simplement parce qu'ils existaient dans les versions précédentes.

## 9. Moderniser la Bibliothèque de jeux

Les neuf ROM maîtresses sont maintenant intégrées durablement.

Chemin actuel :

`%LOCALAPPDATA%\Pokemon-Challenge-Engine\library`

Ne pas modifier leur emplacement ni leur contenu sans nécessité démontrée.

Remplacer l'affichage actuel, très long, par une grille de cartes organisée par génération.

Chaque carte affiche principalement :

- Nom du jeu.
- Génération.
- ROM présente ou absente.
- Statut d'intégrité.
- Modes compatibles.

Prévoir une fiche détaillée repliable contenant :

- Code ROM.
- Région et révision.
- SHA-256.
- Date de vérification.
- Nombre de parties.
- Informations techniques.

Conserver les boutons :
- Vérifier ma bibliothèque.
- Importer un dossier local.

Les neuf ROM doivent toujours être retrouvées automatiquement après les mises à jour et reconstructions Windows.

**Ne jamais modifier les ROM maîtresses.**

## 10. Repenser entièrement l'écran de jeu

C'est l'une des modifications principales.

Mon idée d'origine était d'utiliser l'espace inutilisé autour des écrans Nintendo DS.

Je veux donc :

### Centre : le vrai jeu

Le jeu melonDS doit être au centre et occuper l'espace principal.

Afficher les deux écrans Nintendo DS avec une disposition adaptée à leur résolution et aux proportions de l'interface.

Étudier une véritable intégration de l'affichage melonDS dans PCE, plutôt que montrer un cadre vide disant « Fenêtre externe ».

L'intégration doit préserver les performances, l'affichage, le son, le tactile, les commandes et la stabilité.

Si l'intégration native nécessite de développer une interface ou un composant spécifique, étudier et réaliser la solution compatible avec l'architecture et les licences.

Ne pas présenter une simple fenêtre externe déplacée comme une véritable intégration native. Documenter clairement les contraintes techniques si une intégration complète reste impossible.

### Gauche : les commandes

Afficher un panneau compact comprenant :

- Touches configurées.
- Clavier et manette.
- Modification des commandes.
- Vitesse x1, x2, x4 et MAX lorsque réellement disponibles.
- Save states.
- Commandes utiles.

Ce panneau pourra être masqué pour agrandir le jeu.

### Droite : le suivi du challenge

Afficher les informations utiles selon les règles actives :

- Équipe Pokémon.
- PV et niveaux.
- Pokémon morts.
- Nombre de captures.
- Zones déjà utilisées.
- Badges.
- Plafond de niveau.
- Type Monotype.
- Statut shiny.
- Règles actives.
- Alertes et infractions observées.
- Progression de l'aventure.

Ne pas afficher dix panneaux inutiles lorsqu'une partie classique ne possède aucune règle.

Adapter dynamiquement ce panneau au challenge.

### Navigation

Supprimer « Mode Jeu » du menu principal.

L'écran de jeu s'ouvre naturellement lorsqu'on lance une partie.

Prévoir un retour vers Mes parties et une fermeture propre sans perte de sauvegarde.

## 11. Nettoyage technique du projet

Effectuer un audit du code existant.

Identifier :
- Code mort.
- Classes inutilisées.
- Anciens services DeSmuME.
- Anciennes dépendances.
- Imports inutilisés.
- Code dupliqué.
- Anciennes configurations.
- Interfaces historiques non utilisées.
- Tests obsolètes.
- Documentation dépassée.

Supprimer réellement les éléments inutiles après vérification de leurs références et dépendances.

Ne pas supprimer les tests de sécurité, de sauvegarde ou de compatibilité historique sans les remplacer par des tests équivalents lorsque leur comportement reste nécessaire.

Réorganiser le code pour améliorer sa lisibilité, sa maintenance et sa modularité.

Ne pas confondre réduction du nombre de fichiers et optimisation : éviter les grosses classes monolithiques.

## 12. Compatibilité des neuf jeux

Les neuf jeux doivent rester présents et jouables avec melonDS.

Pour le moment, les cinq jeux Gen IV sont limités aux parties classiques.

Conserver cette limitation tant que les lecteurs mémoire, les règles et les transformations Gen IV ne sont pas réellement implémentés.

Prévoir une architecture commune permettant d'étendre progressivement les quinze challenges aux générations IV et V.

Ne pas interpréter la mémoire Gen IV comme si elle utilisait les structures Gen V.

L'extension complète des challenges à Gen IV sera une phase distincte si elle n'entre pas dans cette refonte.

## 13. Sécurité des ROM et sauvegardes

Conserver impérativement :

- Les neuf ROM sources originales dans `roms sources`.
- Les neuf ROM maîtresses de la bibliothèque permanente.
- Les empreintes SHA-256.
- Une copie ROM indépendante par aventure.
- Les sauvegardes indépendantes.
- Les save states.
- Les backups.
- Les parties historiques.
- Les profils et challenges.
- Les données utilisateur persistantes.

Aucun nettoyage de code ou de build ne doit supprimer ces données.

Aucune ROM personnelle ne doit être poussée sur GitHub ni incluse dans le ZIP Windows général.

## 14. Tests et validation

Après la refonte, exécuter :

- Les tests de navigation et d'interface.
- Les tests de création de partie.
- Les tests de modèles de challenges.
- Les tests de bibliothèque.
- Les tests d'intégrité des neuf ROM.
- Les tests de copie indépendante.
- Les tests de suppression de partie.
- Les tests melonDS.
- Les tests Randomizer et Monotype.
- Les tests de sauvegarde et reprise.
- Les tests de migration.
- Les tests du véritable EXE Windows.
- La suite pytest complète.

Vérifier également les captures d'écran de chaque page à plusieurs résolutions pour détecter les problèmes de défilement, de boutons tronqués, de fenêtres trop grandes ou de mauvaise disposition.

Ne pas annoncer une amélioration de performances sans mesure comparative.

## 15. Nouvelle livraison Windows

Une fois la refonte achevée :

- Reconstruire l'application Windows.
- Produire le nouvel EXE.
- Produire le ZIP portable.
- Conserver les notices et sources nécessaires à la redistribution.
- Vérifier la nouvelle archive.
- Tester l'EXE extrait indépendamment du dépôt.
- Vérifier la récupération automatique des neuf ROM de la bibliothèque.
- Vérifier la conservation des parties et sauvegardes.
- Fournir un rapport des changements.
- Pousser les commits sur la branche de développement.

Ne pas fusionner dans `main` sans mon accord.

---

# Résultat final attendu

Je veux une application Pokémon Challenge Engine plus propre, plus simple et plus cohérente :

**Accueil** : choisir son jeu.

**Mes parties** : retrouver et lancer ses aventures.

**Challenges** : créer et personnaliser ses défis.

**Règles** : comprendre les quinze règles et filtrer le catalogue.

**Paramètres** : gérer la bibliothèque, melonDS et les données personnelles.

**En jeu** : les deux écrans Nintendo DS au centre, les commandes à gauche et les informations du challenge à droite.

**melonDS est le seul émulateur utilisé.**

Les neuf ROM maîtresses restent protégées et chaque partie conserve sa copie indépendante.

Je veux une véritable refactorisation, pas simplement masquer les anciens boutons tout en laissant du code inutile derrière.

Effectuer les modifications, les tests, puis livrer une nouvelle application Windows complète et vérifiée.