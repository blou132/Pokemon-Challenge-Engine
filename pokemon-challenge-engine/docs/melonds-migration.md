# Préservation et migration des anciennes aventures

melonDS est l’unique moteur lancé par PCE. Les anciennes parties restent visibles avec leurs règles, leur historique et leurs références. Une partie DeSmuME exige une migration explicite avant de jouer. Le logiciel ne désinstalle aucun émulateur Windows et ne supprime aucun ancien fichier.

## Migration Gen V

La migration prépare `runs/<uuid>/play-melonds/` en conservant l’identifiant de la partie. La ROM est copiée et vérifiée ; elle n’est pas randomisée de nouveau. L’ancien `play/`, lorsqu’il existe, reste intact. Les anciennes parties non isolées peuvent également être importées à partir de leurs fichiers explicitement associés.

La dernière sauvegarde effectuée **dans le jeu** est copiée dans `migration/`, puis convertie dans le nouveau dossier `saves/`. Le JSON précédent est conservé dans `migration/source-run.json`. Les règles, la seed, les observations et l’historique ne changent pas.

Seules les batteries Gen V reconnues sont acceptées : `.sav` brute de 512 Kio, ou `.dsv` avec le conteneur v0 et le footer exact. La conversion vérifie la stabilité et l’empreinte de la source, crée un nouveau fichier et refuse tout écrasement. Une sauvegarde disparue, un format ambigu ou une ROM altérée bloque l’opération.

Les save states DeSmuME restent conservés mais ne sont pas convertis. Les formats `.dsN` et `.mlN` sont distincts. La migration n’exige pas que DeSmuME soit installé, mais refuse de copier la progression si son ancien processus associé est encore en cours.

## Gen IV

Les cinq jeux Gen IV sont proposés uniquement en nouvelle partie classique. L’import et la conversion de leurs sauvegardes, leurs transformations et leurs challenges sont refusés tant qu’ils ne sont pas validés. Leur mémoire n’est jamais lue avec les structures Gen V.

## Déplacement d’une installation

L’import de données est additif. Il copie les parties et modèles vers le nouveau stockage sans remplacer une destination existante. Il relocalise les chemins des seules copies possédées et la recherche des backups ; les fichiers sources, anciens états, preuves et historiques restent intacts. Les liens, collisions, chemins mêlant plusieurs aventures et empreintes incorrectes sont refusés.

## Mise à jour du moteur

Une copie melonDS plus ancienne peut être remplacée par le composant PCE vérifié installé avec l’application. L’ancien moteur et son manifeste sont conservés sous `component-history/`. Les réglages portables sont recopiés ; les ROM, sauvegardes, save states et backups ne sont pas modifiés. La copie est contrôlée avant sa promotion et un échec de validation restaure l’ancien moteur.

Voir les tests `test_save_conversion`, `test_melonds_run`, `test_moved_data_import`, `test_windows_distribution` et `test_melonds_component_update` et l’[inventaire du nettoyage](legacy-removal-2026-11-06.md).
