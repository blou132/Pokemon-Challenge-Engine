# Mes parties : bibliothèque par jeu

Demande explicite : remplacer la liste globale par les neuf jeux DS groupés en
générations IV/V, puis ouvrir les aventures du jeu choisi dans PCE. Continuer
sur `feat/melonds-integration` depuis `45aa9db`, sans reprendre la refonte générale.

Décision d'implémentation : déplacer la sélection de jeu vers Mes parties,
réutiliser le formulaire à jeu fixé et les contrôleurs existants. L'Accueil
présente PCE et des raccourcis vers les parties, challenges et paramètres.
Des illustrations vectorielles originales locales distinguent les neuf versions.
Cette solution n'ajoute ni téléchargement ni dépendance et reste nette à chaque résolution.

La racine présente cinq jeux Gen IV et quatre Gen V, avec compteurs par jeu et
état de bibliothèque. Un jeu ouvre une page intégrée avec recherche, tri et
filtres locaux, état vide, Nouvelle partie, cartes d'aventures et leurs actions
Jouer, Détails, Sauvegardes, Archiver et Supprimer. Les filtres génération/jeu et
l'ancien panneau global de diagnostic disparaissent ; les diagnostics restent
dans Paramètres. Les aventures de jeux historiques hors catalogue restent
accessibles dans un groupe séparé. La navigation n'écrit aucun fichier de partie.

Le jeu est immuable à la création ; les deux champs restent Configuration et Nom.
Retour et création réussie reviennent à la page du jeu. Une mise à jour de suivi
ne fait pas quitter le jeu actuellement consulté. Archive et suppression passent
par les contrôleurs et confirmations existants ; l'archivage conserve tout.

Sauvegardes ouvre un inventaire intégré de l'aventure, y compris inactive, sans
lancement de melonDS. Les backups sont filtrés par chemin de sauvegarde exact.
Le gestionnaire existant reste disponible pour l'aventure active, avec ses
confirmations et contrôles ; aucune copie/suppression automatique au simple affichage.

Invariants : melonDS seul, Gen IV classique uniquement, stockage permanent et
neuf maîtresses inchangés, copies ROM indépendantes, aucun import ni migration,
aucune donnée personnelle dans Git/ZIP, aucune modification SAC/certificats/main.
Livraison Windows de développement non signée, limitée par le blocage SAC connu.

Validation : tests synthétiques de navigation, actions par UUID, sauvegardes de
deux aventures du même jeu, états vides/historiques, résolutions 1060×640,
1366×768 et 1920×1080 ; suite complète, contrôle ZIP et self-test isolé.
