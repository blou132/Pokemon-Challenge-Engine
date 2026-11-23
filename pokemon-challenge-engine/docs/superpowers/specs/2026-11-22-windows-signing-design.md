# Préparation de la signature Windows

Demande du 22 novembre 2026 : conserver Smart App Control activé, auditer
l'éligibilité SignPath et préparer une distribution signée sans inventer de
certificat, modifier les données personnelles ou déclarer la recette terminée.

## Décision technique

Un point de signature synchrone, explicitement configuré, s'exécute sur les
copies assemblées par chaque packager avant le calcul de ses manifestes.
Cette option garde la chaîne actuelle utilisable pour les builds de développement.
Une option exigeant la signature interdit d'oublier sa configuration pour une
future livraison signée. Sans fournisseur disponible, seuls des tests synthétiques
et un audit Authenticode en lecture seule sont exécutés.

Le module `tools/windows_signing.py` charge une configuration privée située hors
du projet : commande sous forme de liste d'arguments, cibles relatives explicites,
empreintes des certificats attendus et délai maximal. Aucun shell implicite,
certificat créé, secret embarqué ou réglage de confiance Windows modifié.
L'adaptateur d'un fournisseur pourra attendre son approbation personnelle avant
de terminer ; il devra renvoyer les fichiers signés dans le staging indiqué.

## Ordre et limites de confiance

1. Assembler un nouveau composant melonDS ; signer les cibles explicitement
   autorisées par le fournisseur et vérifier tous ses PE avec Authenticode.
2. Refuser toute modification hors cibles ou changement d'inventaire ; calculer
   ensuite `pce-bridge.json`, puis `component-manifest.json`.
3. Faire examiner le nouveau hash de pont avant son ajout manuel aux empreintes
   autorisées par `melonds_runtime.py`. Aucun manifeste ne s'autorise lui-même.
4. Construire PCE avec ce composant signé ; signer les PE PCE/Python/Qt autorisés.
   Les composants `third-party/` et `application-source/` sont immuables à cette
   étape. Tous les PE distribués doivent passer la vérification.
5. Calculer le manifeste final, le ZIP et son SHA-256 après signature ; vérifier
   l'archive et réauditer les signatures de son extraction.

`Valid` selon Authenticode et un horodatage ne suffisent pas à promettre une
acceptation Smart App Control : le fournisseur doit être reconnu et une recette
sur cet ordinateur avec la protection active reste indispensable. Une DLL
upstream non signée bloque la voie stricte ; sa signature ne doit pas être
attribuée à PCE sans autorisation du fournisseur.

## Préservation et critères de réussite

Les packagers créent des sorties neuves et travaillent sur des copies, jamais
sur les composants installés dans une aventure. Les neuf archives, maîtresses,
manifeste personnel, parties et sauvegardes restent hors périmètre. Aucun jeu
réel ni changement de politique Windows n'est nécessaire pour préparer la chaîne.

Les tests doivent exercer signatures absentes/invalides, mauvais signataire,
échec de commande, cibles hors périmètre, liens, altération d'un fichier non
autorisé, signature avant empreintes et absence de publication après échec.
La validation finale reste ouverte jusqu'au fournisseur disponible, puis à
l'affichage réel, la sauvegarde et la reprise avec un nouveau processus.
