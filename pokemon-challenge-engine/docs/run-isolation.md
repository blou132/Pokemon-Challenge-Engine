# Fichiers propres à une aventure

Une nouvelle aventure conserve `runs/<uuid>/run.json` et crée `play-melonds/`. Cet espace contient une ROM portant le jeu et son UUID, une copie vérifiée du moteur, sa configuration portable, les sauvegardes `.sav`, les save states et les backups.

## Préparation

La référence de la maîtresse contient le SHA-256, l’identité ROM et son emplacement dans la bibliothèque permanente. La préparation relit cette référence et vérifie la maîtresse avant la copie. Une transformation reçoit uniquement une copie privée. Le résultat et ses preuves sont copiés dans l’aventure ; la source n’est jamais modifiée.

Un dossier de staging appartenant à l’opération reçoit les fichiers. La publication n’intervient qu’après vérification des empreintes, de l’identité, des chemins et du composant. Les modifications concurrentes, liens, fichiers partagés et incohérences de provenance sont refusés. Une erreur avant publication ne nettoie que ce staging ; une publication durable conserve les fichiers désormais référencés.

Aucune sauvegarde fictive n’est créée. Une absence de `.sav` n’est autorisée que si l’aventure n’en a jamais importé ni observé. Après sa première apparition, le marqueur `save-observed.json` empêche de traiter sa disparition comme une nouvelle partie. Un backup de lancement demandé avant la première sauvegarde est différé jusqu’à la création réelle du fichier.

## Reprise et suppression

La reprise vérifie les fichiers possédés, les empreintes, les chemins de sortie et la provenance des transformations. Une copie disparue n’est jamais remplacée automatiquement par la maîtresse ou une ancienne sauvegarde partagée. Le moteur est lancé avec son identité de session et sa ROM ; le suivi reste attaché à cette aventure.

La suppression est bornée à son dossier UUID et précédée d’un inventaire. Elle refuse une session active, un processus encore vivant, des références partagées entre parties, des liens, des modifications concurrentes et les fichiers ambigus. Les fichiers externes référencés restent hors de son périmètre.

## Compatibilité historique

`play/` désigne l’ancien format DeSmuME et reste lisible pour la migration/import. Il n’est plus préparé ni lancé par PCE. La [migration melonDS](melonds-migration.md) crée un nouvel espace et conserve l’ancien. Les save states ne sont pas convertis.

Une mise à jour du composant melonDS conserve l’ancien dossier moteur et son manifeste sous `component-history/<identifiant>/`. La configuration portable est recopiée, sans toucher à la ROM ou aux sauvegardes. Une validation finale défaillante restaure l’ancien moteur.

## Tests

`test_run_isolation`, `test_melonds_run`, `test_melonds_component_update`, `test_run_first_save_backup`, `test_moved_data_import`, `test_run_deletion` et `test_run_randomizer_isolation` utilisent des données synthétiques. Ils couvrent les copies indépendantes, les sauvegardes, les rollbacks, la concurrence, les chemins croisés et les migrations.
