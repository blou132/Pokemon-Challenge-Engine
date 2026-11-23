# Windows Signing Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Préparer une chaîne vérifiable de signature Windows en conservant Smart App Control.

**Architecture:** Signature explicite des copies assemblées, vérification Authenticode, puis manifestes et ZIP. Les composants déjà inventoriés ne sont pas resignés à l'étape Windows.

**Tech Stack:** Python, PowerShell Windows, packagers existants, pytest synthétique.

**Spec:** [Conception](../specs/2026-11-22-windows-signing-design.md).

## Global Constraints

- Aucun certificat fabriqué, service acheté ou compte créé automatiquement.
- Aucune modification de Smart App Control ni des magasins de confiance.
- Aucune écriture dans ROM, bibliothèque, partie, sauvegarde ou ancien build.
- Configuration privée hors projet ; commande explicite et `shell=False`.
- Aucune modification automatique des hashes melonDS autorisés.
- Branche `feat/melonds-integration` uniquement ; aucune fusion `main`.

## Review Focus

- Un hook échoue ou remplace un fichier hors cible : aucune livraison publiée.
- Une DLL upstream reste non signée : la voie stricte échoue explicitement.
- Un chemin de cible traverse un lien ou sort du staging : refus avant commande.
- Le composant melonDS déjà signé est copié dans le bundle Windows : ses octets et manifestes restent identiques.
- Les signatures sont vérifiées mais le fournisseur n'est pas reconnu par SAC : aucune promesse de recette réussie.

## Tasks

- [x] Auditer licences, provenance et conditions SignPath ; documenter les démarches et les décisions réservées au propriétaire.
- [x] Ajouter `tools/windows_signing.py` et `tests/test_windows_signing.py` : tests rouges puis validations des cibles, commandes et résultats Authenticode ; CLI d'audit en lecture seule.
- [x] Intégrer le module dans `tools/package_melonds.py` et `packaging/windows/build_windows.py` avant leurs empreintes ; tester l'ordre, les copies et l'arrêt sur échec dans `tests/test_signing_packagers.py`.
- [x] Écrire le guide opérateur avec configurations sans secret, vérification après extraction, approbation fournisseur et recette réelle restant à exécuter.
- [x] Exécuter les tests ciblés, les audits réels en lecture seule des composants existants, la revue et l'audit Git. Livraison de préparation sur la branche de travail uniquement.
- [ ] **Après accès fournisseur et approbation personnelle :** signer les nouveaux composants, examiner les empreintes, reconstruire et vérifier le ZIP, puis exécuter la recette melonDS/sauvegarde/reprise sous SAC actif.

## Vérification du 23 novembre

156 tests ciblés réussis. Revue indépendante du code et des guides sans défaut
bloquant. Preuves privées sous `runtime/signing-20261122/` : cycles rouges/verts,
audits de 50 PE natifs et 282 PE Windows, preuve embarquée complémentaire des
8 résultats de catalogue, conservation des 19 fichiers de bibliothèque.
La protection Windows reste active ; aucun PE n'a été signé ni jeu exécuté.
