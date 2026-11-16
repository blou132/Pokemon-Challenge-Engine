# Affichage melonDS intégré

PCE dessine les deux écrans DS dans son propre widget PySide6. Le moteur melonDS
reste un processus C++ Qt5/SDL isolé, dont la fenêtre de jeu n'est pas affichée.
Il n'y a ni reparentage Windows, ni déplacement d'une fenêtre au-dessus de PCE,
ni capture du bureau. Le son et la lecture des manettes restent gérés par SDL.

## Contrat et limites

`PCE_EMBEDDED=1` active ce mode uniquement avec une session PCE valide.
`PCE_PARENT_PID` permet une fermeture Qt normale si le processus PCE disparaît.
Le lanceur conserve le répertoire privé de la partie et les deux variables du
pont existant. La commande `close` utilise la même boîte de commandes vérifiée
que les vitesses et les save states ; elle ferme le moteur après son accusé.

Le rendu intégré utilise actuellement le renderer logiciel melonDS, à la
résolution native 256 × 192 pour chaque écran. Les options OpenGL sont
désactivées dans son dialogue vidéo. Une intégration du renderer OpenGL devra
extraire sa texture composée, puis être validée séparément. Les options de
disposition verticale, horizontale et automatique appartiennent à PCE.
Aucune amélioration de performances n'est déduite de cette architecture.

Le clavier DS et le tactile sont reçus par le widget PCE. Les raccourcis natifs
de la fenêtre melonDS ne sont pas transférés comme des événements clavier
Windows ; les commandes proposées dans PCE passent par les API de session.
L'écran inférieur seul reçoit le tactile, transformé dans l'intervalle
`x=0..255`, `y=0..191`, indépendamment de la taille et du DPI du widget.

## Transport Windows version 1

Le moteur crée deux mappings Windows dans l'espace de noms de la session
Windows, `Local\PCE-<session>-video` et `Local\PCE-<session>-input`, et deux
mutex de même nom suffixés par `-lock`. Le nom aléatoire de session contient
128 bits. Le moteur refuse les objets préexistants. Python ouvre uniquement
les objets existants, sans créer une fausse session de remplacement.

Chaque en-tête contient un magic, une version, une taille fixe, le PID du
moteur, la session, le SHA-256 de sa ROM privée, un compteur et une date
monotone Windows. La vidéo a un en-tête de 256 octets puis deux blocs RGB32
de 196 608 octets, écran supérieur puis écran inférieur. L'en-tête est borné
et validé avant toute utilisation. Python garde un handle du processus lancé,
et refuse l'utilisation de la session terminée ou marquée `stop`.

Les mutex empêchent une image ou une entrée partiellement copiée. Les attentes
sont non bloquantes ; une image occupée est ignorée, sans ralentir la boucle
d'émulation. La publication vidéo est limitée par temps réel, indépendamment
des vitesses x2, x4 et MAX. QImage possède sa propre copie après lecture.

L'entrée porte le masque des douze boutons DS, le tactile et un indicateur de
focus. PCE renouvelle son état toutes les 50 ms et envoie les changements
immédiatement. Après 300 ms sans entrée valide, le moteur relâche les touches
et le tactile. Perte de focus, changement d'application, masquage et fermeture
relâchent aussi les commandes. Les boutons DS de la manette SDL n'agissent que
lorsque le widget autorise la saisie ; ses raccourcis natifs restent gérés par
SDL et ne sont pas transmis par le widget. La sortie audio conserve le
fonctionnement natif.

## Sources, compilation et validation

Les modifications sont dans `native/melonds/PCEDisplay.h`,
`PCEWindowCommands.h` et `tools/prepare_melonds_source.py`. La préparation exige
le commit amont exact `b86390e4428bf38ce4c1ce0e9ca446d6d25955e8` et un checkout
propre. `tools/build_melonds.ps1` utilise MSYS2 UCRT64, Qt5 dynamique, SDL2,
GCC et Ninja, avec GDB désactivé. Le packager inclut les sources modifiées et
les notices ; l'annexe des sources des dépendances reste requise.

Les tests `test_melonds_display.py` et `test_melonds_display_widget.py`
utilisent exclusivement des pixels et des entrées synthétiques. Avec
`PCE_CXX` renseigné, un producteur C++ réel vérifie les deux mappings Windows
et l'expiration des touches. Ils ne lancent aucun jeu personnel. Les essais
de jeux, du son et des périphériques doivent être consignés séparément.

Référence du mécanisme Windows : [Creating Named Shared Memory](https://learn.microsoft.com/en-us/windows/win32/memory/creating-named-shared-memory).
