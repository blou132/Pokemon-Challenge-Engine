# Jouer une aventure

L’espace de jeu s’ouvre depuis **Jouer** ou **Reprendre** dans une aventure. Il n’apparaît pas dans le menu principal.

Le centre reçoit les images produites par le moteur melonDS PCE. Les commandes compactes sont à gauche ; le suivi utile au challenge sélectionné est à droite. Les informations de règles sont limitées aux données réellement disponibles. Une partie classique n’affiche pas de panneaux de contraintes inutiles.

Les commandes de vitesse x1, x2, x4 et MAX, de disposition et de save states passent par la session native identifiée. L’interface attend l’accusé du moteur avant d’annoncer une commande appliquée. Une vitesse configurée ne garantit pas un débit machine précis. Les save states respectent la politique de l’aventure ; une interdiction ou un état de combat inconnu peut refuser l’action.

Les contrôles clavier, manette et tactile sont fournis par le composant natif. Les diagnostics et paramètres sont des actions contextuelles ; aucune connexion manuelle Lua n’est nécessaire.

Le retour aux parties et la fermeture demandent un arrêt normal de la session possédée et attendent l’arrêt du processus. PCE ne termine pas arbitrairement d’autres processus. Enregistrez dans Pokémon pour conserver la dernière progression ; un backup n’invente pas une sauvegarde qui n’a pas été produite par le jeu.

Les modalités techniques et preuves de l’affichage sont décrites dans la documentation du composant melonDS et le rapport de livraison. Les anciens essais datés ne prouvent pas automatiquement les performances ou le comportement de la refonte.
