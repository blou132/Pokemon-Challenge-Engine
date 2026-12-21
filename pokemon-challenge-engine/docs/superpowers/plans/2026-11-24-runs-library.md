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
- [ ] Commit, construire un nouveau ZIP de développement, vérifier inventaires,
  sources et self-test isolé, comparer la conservation des 19 fichiers protégés.
- [ ] Documenter commits, fichiers, tests et état de Smart App Control ; conserver
  la branche locale sans publication automatique.

## Points de revue

Navigation ne doit jamais activer/lancer une aventure. Backups filtrés par source
exacte, pas simplement par jeu. Aventures historiques toujours consultables.
Archive/suppression confiées aux contrôleurs existants. Les notifications d'une
autre aventure ne doivent pas remplacer le jeu consulté ni la sélection utilisateur.
