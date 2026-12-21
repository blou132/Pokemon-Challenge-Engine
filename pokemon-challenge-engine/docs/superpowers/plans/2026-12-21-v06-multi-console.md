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
