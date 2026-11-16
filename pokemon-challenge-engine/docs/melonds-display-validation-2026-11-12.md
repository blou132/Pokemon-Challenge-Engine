# Validation de l'affichage intégré — 12 novembre 2026

Les neuf jeux de la bibliothèque personnelle ont été lancés depuis des copies
de validation indépendantes, dans un widget `MelonDSDisplayWidget` Windows
visible. Le moteur utilisé est le composant `melonDS 1.1-pce.2` avec le transport
`windows-framebuffer-v1`. Ce contrôle porte sur le widget et le moteur ; il ne
remplace pas la validation de navigation de la fenêtre principale ni celle de
l'EXE final.

## Essais réels

Chaque essai a vérifié le SHA-256 de la copie, son indépendance par rapport à la
maîtresse, les deux images natives, les entrées clavier et tactiles transmises,
le relâchement à la perte de focus, l'absence de fenêtre de jeu native visible,
les dispositions verticale et horizontale, une fermeture native avec code 0 et
la disponibilité de la partie au contrôle de reprise.

| Jeu | Image et commandes | Pic audio de la scène échantillonnée |
| --- | --- | ---: |
| Noir | validées | presque nul |
| Noir 2 | validées | 0,820404 |
| Diamant | validées, suivi limité à l'identité | presque nul |
| Or HeartGold | validées, suivi limité à l'identité | 0,429810 |
| Perle | validées, suivi limité à l'identité | presque nul |
| Platine | validées, suivi limité à l'identité | presque nul |
| Argent SoulSilver | validées, suivi limité à l'identité | 0,508545 |
| Blanc | validées ; état sauvegardé, chargé et rechargé après redémarrage | presque nul |
| Blanc 2 | validées | 0,847900 |

Pour Blanc, le fichier d'état a conservé son empreinte entre la fermeture du
premier processus et son chargement par un nouveau processus. Cela valide la
reprise d'un save state natif ; ce parcours ne prouve pas une nouvelle sauvegarde
effectuée depuis le menu du jeu.

Le compteur audio Windows a identifié une session du PID melonDS dans les dix
lancements, dont la reprise de Blanc. Le pic mesure un signal de sortie par
processus, entre 0 et 1. Les valeurs significatives de quatre scènes attestent
d'une sortie audio ; les autres échantillons, presque silencieux, ne permettent
pas de conclure sur leur musique. Aucun enregistrement sonore ni jugement sur
la qualité des haut-parleurs n'a été utilisé. Référence :
[IAudioMeterInformation](https://learn.microsoft.com/en-us/windows/win32/api/endpointvolume/nn-endpointvolume-iaudiometerinformation).

Les captures privées montrent les deux écrans dans le widget PCE, y compris le
menu de Blanc après rechargement et l'introduction tactile d'Or HeartGold. Elles
restent hors du dépôt et des distributions, avec les rapports et données de test.

## Mesures et limites

Sur des échantillons de trois secondes à la vitesse x1, la différence du compteur
de publication natif divisée par le temps écoulé va de 36,96 à 40,32 publications
par seconde. La boucle de test traite les événements Qt avec des pauses de
3 ms ; le widget interroge le transport toutes les 16 ms. Le compteur augmente
dans le producteur C++ à chaque publication : les images non dessinées par Qt
sont donc également comptées. Cette mesure ne donne ni les FPS d'émulation ni
une comparaison avec une version antérieure et ne promet pas un affichage à
60 FPS.

Les lancements de la matrice terminée ont donné une première image après 2,83 à
11,69 secondes, vérifications du lanceur comprises. Un essai initial de Noir 2
sur une copie fraîche a demandé 33,75 secondes. Le délai de test a été étendu à
90 secondes ; ces observations isolées ne constituent pas une mesure de temps
de démarrage garantie. Un autre essai a confirmé qu'une perte de focus Windows
produit bien un masque de touches nul ; le script de validation a ensuite
réactivé sa propre fenêtre avant de simuler les touches.

Les essais couvrent le démarrage et les commandes, pas une partie complète.
Aucune manette physique n'a été actionnée. Les jeux Gen IV n'ont exposé que
`heartbeat` et `game_identity`, sans équipe décodée avec les structures Gen V.

## Protection des données et composant

Les neuf archives sources, les neuf ROM maîtresses et le manifeste permanent
ont les mêmes SHA-256, tailles et dates de modification avant et après les
essais. Aucune réimportation n'a été effectuée. Les processus lancés pour la
matrice sont tous terminés ; aucune fermeture globale de melonDS n'a été utilisée.

Le contrôle du composant a confirmé les 118 fichiers de son manifeste, les
empreintes des sources PCE et la présence des sources modifiées dans l'archive
de 754 entrées. Son manifeste runtime `pce-bridge.json` a l'empreinte :

```text
6bd37c7aaf36a4c44d8c3e7b1adb9cdf6887df1af48147519adc50a36d98d543
```

La compilation utilise le commit melonDS amont
`b86390e4428bf38ce4c1ce0e9ca446d6d25955e8`, MSYS2 UCRT64, GCC 16.2,
Qt5 dynamique, SDL2 et Ninja, sans serveur GDB. Le rendu intégré est logiciel.
Les sources melonDS modifiées sont sous GPL-3.0-or-later ; les notices et sources
des dépendances doivent accompagner la distribution, selon la recette décrite
dans [melonds-display.md](melonds-display.md).

Les contrôles synthétiques précédents ont aussi exécuté un producteur C++ réel,
la validation des en-têtes et de l'expiration des entrées, les actions Qt de
focus/tactile, les quatre vitesses natives et le watchdog de fermeture après
disparition du parent. Ils utilisent exclusivement des données générées.
