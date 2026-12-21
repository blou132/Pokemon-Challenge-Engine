# Runs library implementation plan

**Goal:** Gérer les aventures dans Mes parties par jeu et génération.
**Architecture:** Cartes locales, page de jeu intégrée, contrôleurs persistants conservés.
**Tech Stack:** Python/PySide6, pytest synthétique, packager Windows existant.
**Spec:** [Conception](../specs/2026-11-24-runs-library-design.md).

## Contraintes

Branche feat/melonds-integration ; aucune fusion main. Aucun accès en écriture aux
ROM, parties ou sauvegardes personnelles. Aucune signature ou modification SAC.
Ne pas reconstruire avant que les fichiers sources soient figés.

## Travaux et preuves

- [x] Auditer les points de réutilisation ; cartes GameCard et tests isolés (8 tests).
- [x] Ajouter tests rouges de bibliothèque 5/4, sélection stricte par jeu, jeu fixé,
  retours, archive/suppression par UUID et actualisation sans déplacement.
- [x] Réécrire RunsPage, simplifier HomePage, intégrer les parcours MainWindow ;
  adapter les tests des anciens filtres globaux sans perdre leur couverture.
- [x] Inventaire intégré AdventureSavesPage, test séparation de deux sauvegardes
  du même jeu et absence d'écritures ; accès au gestionnaire existant.
- [x] Suite complète : 2 669 tests réussis, 5 tests natifs ignorés faute de
  compilateur configuré ; revue indépendante et captures aux trois résolutions.
  L'archivage a été corrigé après la revue.
- [x] Corriger la détection d'une source modifiée pendant l'import malgré des
  métadonnées inchangées ; test de non-régression et tests ciblés réussis.
- [x] Commits locaux, ZIP de développement, inventaires et sources vérifiés ;
  comparaison des 19 fichiers protégés après construction.
- [x] Documenter commits, tests et état de Smart App Control ; conserver la
  branche locale sans publication automatique.
- [ ] Exécuter le self-test du paquet et valider melonDS avec Smart App Control
  actif, après résolution de la signature et retour à un environnement approprié.

## État du 21 décembre 2026

Le ZIP de développement non signé a été construit depuis le commit `f15da21`
et vérifié statiquement après extraction : 1 184 fichiers et 196 fichiers source,
aucune ROM ni sauvegarde personnelle détectée. SHA-256 du ZIP :
`ad2f88ef6656c34ecad27b1c604d1c56f62b39364d7433bc1072aaa03495cbde`.
Le contrôle Authenticode indique `NotSigned` pour PCE et melonDS. Aucun exécutable
du paquet, jeu ou émulateur n'a été lancé pendant cette vérification.

Le contrôle en lecture seule des neuf archives, neuf maîtresses et du manifeste
correspond à la référence. La valeur Windows `VerifiedAndReputablePolicyState`
était `1` le 24 novembre et `0` le 21 décembre ; selon Microsoft, `0` indique
l'état désactivé. Aucun réglage de sécurité n'a été modifié dans ce travail.
Le lancement sous Smart App Control actif reste à valider après signature reconnue.

## Points de revue

Navigation ne doit jamais activer/lancer une aventure. Backups filtrés par source
exacte, pas simplement par jeu. Aventures historiques toujours consultables.
Archive/suppression confiées aux contrôleurs existants. Les notifications d'une
autre aventure ne doivent pas remplacer le jeu consulté ni la sélection utilisateur.
