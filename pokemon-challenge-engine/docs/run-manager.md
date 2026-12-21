# Mes parties

Guide du parcours de la refonte melonDS, mis à jour le 21 décembre 2026.
Les validations historiques V0.4.1 restent dans le [rapport de vérification](verification.md).
Elles ne valident pas automatiquement cette interface ni son nouvel EXE.

Une **partie (run)** est une aventure persistante, avec sa propre ROM, ses
sauvegardes et sa progression. Un **challenge**, enregistré comme profil,
est une configuration réutilisable. Plusieurs aventures du même jeu peuvent
coexister ; une seule reçoit le suivi actif à la fois.

L'application s'ouvre sur **Accueil**. **Mes parties** sert à retrouver, reprendre,
archiver et supprimer les aventures. **Challenges** est une rubrique distincte
pour créer, modifier, dupliquer et supprimer les modèles. **Règles** explique
les règles sans remplacer les vérifications de compatibilité de la création.

## Créer une aventure

1. Dans **Mes parties**, choisir l'un des neuf jeux puis **Nouvelle partie**.
2. Dans la page intégrée, choisir **Configuration** : **Partie classique** ou un
   challenge enregistré compatible. Le **Nom de la partie** est proposé et modifiable.
3. Cliquer sur **Créer la partie**. La copie et les contrôles s'effectuent hors du
   thread graphique. Le jeu reste fixé ; revenir à la bibliothèque pour en choisir un autre.
4. La carte apparaît dans **Mes parties**. Cliquer ensuite sur **Jouer** : créer
   une aventure ne lance pas automatiquement l'émulateur.

Le bouton **Nouvelle partie** de la fiche du jeu conserve ce choix. Pour composer
une configuration, utiliser **Challenges** puis l'enregistrer avant de créer
l'aventure. **Créer une partie** depuis un challenge présélectionne ce modèle et
son jeu. Les règles, paramètres et seed sont copiés dans l'aventure ; modifier ou
supprimer le modèle ne change pas les parties créées. La provenance des transformations
reste associée à l'aventure. La progression historique du profil reste conservée
dans son volet dédié et n'est pas fusionnée avec la nouvelle aventure.

melonDS, la ROM maîtresse, les dossiers et les paramètres de lancement sont
résolus automatiquement. La bibliothèque permanente se trouve à
`%LOCALAPPDATA%\Pokemon-Challenge-Engine\library`, en développement, avec l'EXE
et en mode portable. Les jeux déjà importés ne sont pas réimportés lors des mises
à jour. Si un jeu manque, utiliser **Paramètres → Bibliothèque de jeux** ; une
ancienne référence externe ne remplace pas silencieusement la maîtresse absente.

Chaque nouvelle aventure vérifie le SHA-256 de sa maîtresse et produit une copie
indépendante. Les outils Randomizer, Monotype ou Shiny reçoivent uniquement une
copie privée. Les sources, maîtresses et leur manifeste restent protégés.
Une préparation échouée après création du suivi conserve la partie et les données
récupérables, avec une erreur explicite. La présence d'une carte ne prouve pas
que la copie est prête ou que le jeu a démarré.

Une aventure neuve n'hérite d'aucune sauvegarde précédente. Le jeu crée lui-même
sa sauvegarde `.sav` dans son dossier ; PCE ne fabrique pas de sauvegarde Pokémon.
**Gen IV reste limité aux parties classiques** : pas de challenge, transformation,
import de sauvegarde ou suivi d'équipe par un lecteur Gen V.

## Importer des données précédentes

Les imports se trouvent dans **Paramètres → Données et sauvegardes**, à l'écart
du formulaire normal :

- **Importer une ancienne installation…** copie les aventures, modèles et
  préférences compatibles. Choisir le dossier contenant `runs` et `profiles`.
  Les collisions sont refusées et les préférences déjà présentes sont conservées.
- **Importer une sauvegarde de jeu…** crée une nouvelle partie classique Gen V
  depuis une batterie `.sav` ou `.dsv` reconnue. Choisir le jeu correspondant
  exactement au fichier. La source est conservée ; les save states ne sont pas
  des sauvegardes batterie.

Une ancienne partie DeSmuME reste visible avec son identité, ses règles et son
historique. **Détails → Sauvegardes → Copier cette aventure vers melonDS…**
prépare une migration explicite avant de jouer. La ROM est copiée et vérifiée,
sans nouvelle randomisation. La dernière sauvegarde du jeu compatible est copiée
puis convertie dans le nouvel espace `play-melonds/`. L'ancien `play/`, les fichiers
de provenance, backups et save states sont conservés. Les save states DeSmuME
ne sont pas convertis. Fermer les anciens processus associés avant la copie ;
PCE ne lance ni ne désinstalle DeSmuME.

Les formats acceptés, refus et contrôles sont détaillés dans la
[migration](melonds-migration.md) et la [distribution Windows](windows-distribution.md).

## Retrouver et reprendre

La bibliothèque regroupe les neuf jeux par génération. Chaque fiche de jeu
propose une recherche par nom et des filtres de challenge et de statut ; les
tris portent sur la dernière session, la création, le nom et le temps suivi.
Après création, la carte est mise en évidence ; seuls les filtres qui la
masqueraient sont réinitialisés, avec une indication. Le résumé discret de
bibliothèque s'ouvre dans les paramètres.

**Jouer** ou **Reprendre** vérifie l'environnement de cette aventure, active son
identifiant puis ouvre l'espace de jeu intégré. Ses fichiers indépendants priment
sur les préférences globales. Une copie ROM altérée ou une sauvegarde déjà
observée devenue absente bloque la reprise ; aucun autre fichier n'est associé
en silence. Une aventure déjà isolée peut être reprise sans ses anciennes sources.

L'identifiant demandé, le contrôleur actif et `runs/active.json` doivent
correspondre. Une réponse asynchrone ancienne ne peut pas remplacer la partie
demandée. Une préparation ou une écriture préalable au lancement doit se terminer
avant de demander une autre aventure.

Si une session tourne encore, **Fermer la session et continuer** rappelle de
sauvegarder dans le jeu, demande la fermeture normale du processus melonDS suivi,
attend son arrêt puis arrête le suivi avant la reprise suivante. Un dialogue natif
ou un délai dépassé est signalé ; PCE ne force pas la terminaison. Le retour vers
Mes parties depuis le jeu attend également l'arrêt du moteur. Après redémarrage
de PCE, la sélection persistante est retrouvée sans lancer automatiquement le jeu.

Les statuts sont **Préparation**, **En cours**, **Terminée**, **Abandonnée** et
**Archivée**. Pour reprendre une partie terminée, abandonnée ou archivée, la remettre
explicitement en préparation ou en cours. Aucun statut « partie perdue » n'est déduit.

## Consulter et corriger la progression

**Détails** comporte six sections : Aperçu, Progression, Équipe, Règles,
Historique et Sauvegardes. Elles présentent les règles copiées, notes, dates,
événements, badges et captures consignés, équipe observée et fichiers associés.
Le panneau en jeu s'adapte aux règles actives ; les informations inconnues restent
signalées comme telles. Gen IV ne reçoit pas de suivi d'équipe Gen V.

Les captures et badges restent manuels. Un ajout à l'équipe ne prouve pas une
capture. Le temps affiché est celui des sessions suivies par PCE, pas la durée
interne de la sauvegarde Pokémon. Les règles observées ne prétendent pas bloquer
les actions en combat.

Le menu **Actions manuelles** permet les captures, notes, badges et déclarations
nécessaires aux règles actives. Pour une mort, choisir un individu connu conserve
son identité ; saisir seulement un nom crée une déclaration manuelle sans attribuer
arbitrairement un Pokémon de même espèce. Les observations de K.O. à vérifier
peuvent être confirmées dans la fiche. Une correction conserve l'événement initial
et son historique. Un mort confirmé reste mort dans PCE après un soin ; aucun
Pokémon n'est déplacé ni modifié dans le jeu. Voir [permanent-death.md](permanent-death.md).

## Sauvegardes, save states et backups

La progression PCE dans `run.json`, la batterie Pokémon `.sav`, les save states
melonDS et les backups sont distincts. Sauvegarder dans le menu du jeu avant de
fermer : PCE ne déclenche pas cette action à votre place.

Les sauvegardes de l'aventure sont accessibles depuis sa fiche ou le panneau en
jeu. Les chemins restent propres à cette partie. Le dernier backup est recherché
pour le chemin exact de la sauvegarde ; deux fichiers de même nom dans des aventures
différentes ne sont pas confondus. L'inventaire seul n'écrit aucun fichier.

Les backups automatiques sont désactivés par défaut. Les préférences permettent
un backup au lancement, à la fermeture ou périodique, avec intervalle et rétention.
Pour une nouvelle aventure, le backup de lancement attendu est différé jusqu'à
l'apparition de la première sauvegarde. La rétention ne supprime que les copies
créées et reconnues par PCE. Un backup manuel reste possible.

La restauration demande confirmation et l'arrêt de melonDS. La sauvegarde actuelle
est conservée dans un backup de sécurité avant remplacement. Les commandes de
save states utilisent les slots natifs de l'aventure et attendent leur accusé ;
la politique de la partie peut les interdire, notamment si l'absence de combat
n'est pas confirmée. Charger un état rembobine le jeu sans effacer l'historique PCE.

## Archiver ou supprimer

**Archivée** conserve tous les fichiers et la progression. **Supprimer cette
partie…** exige l'arrêt de sa session et présente le dossier, la taille et
l'inventaire exact des fichiers concernés. L'annulation est le choix par défaut.
Une modification après cet aperçu exige une nouvelle vérification. Les références
croisées vers une autre aventure, liens ou parties illisibles bloquent la suppression.

La suppression reste bornée au dossier de l'aventure : elle ne suit pas les
références externes et ne touche ni aux archives sources, ni aux maîtresses, ni
au manifeste de bibliothèque. Les mises à jour du moteur conservent aussi l'ancien
composant et ses préférences sans remplacer ROM, sauvegardes, états ou backups.
Voir [l'isolation](run-isolation.md), [le stockage](run-storage.md) et
[l'autosave](run-autosave.md).

## Validation

Les tests automatiques utilisent des racines temporaires et des données
synthétiques : création au jeu fixé, modèles indépendants, activation, reprise,
concurrence, sauvegardes, migration et suppression contrôlée. Les essais réels,
les captures et la validation d'un EXE reconstruit doivent être rapportés avec
leur date et leur périmètre ; ce guide ne les déclare pas accomplis.
