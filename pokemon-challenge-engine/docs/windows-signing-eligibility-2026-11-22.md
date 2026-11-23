# Audit de signature Windows — 22–23 novembre 2026

**Conclusion : aucune admission SignPath Foundation ni signature reconnue n'est acquise.**
Les conditions publiées ne sont pas satisfaites en l'état pour PCE et son melonDS
modifié. Le périmètre analysé est une signature à titre individuel en France.
Smart App Control reste actif. Cet audit prépare une décision fournisseur ; il
n'attribue aucune nouvelle licence au code.

## État du dépôt et des licences

La reprise est partie de `75a4ae6f425c438de27e524372873750ad13c930`, sur
`feat/melonds-integration`, alors propre et synchronisée. Les modifications de
préparation sont limitées aux outils de distribution, tests et documentation.
La branche `main` n'est pas fusionnée. Le build B existant reste historique et
non signé ; sa réussite finale n'est pas déclarée.

| Élément vérifié | Constat | Conséquence |
| --- | --- | --- |
| Application PCE | Aucun fichier de licence globale ni déclaration explicite couvrant l'application Python n'a été trouvé dans les fichiers suivis. `tools/randomizer/COPYING` ne couvre pas automatiquement le reste du dépôt. | La visibilité publique du dépôt ne démontre pas une licence OSI. Le titulaire des droits doit choisir et autoriser la licence avant toute candidature OSS. |
| melonDS | Version 1.1, révision `b86390e4428bf38ce4c1ce0e9ca446d6d25955e8`, source amont GPLv3 ; cinq ajouts `native/melonds/*.h` portent `GPL-3.0-or-later`. | La modification garde ses obligations de licence et de sources correspondantes. Une signature ne les remplace pas. |
| Provenance du fork | `prepare_melonds_source.py` applique les modifications à une révision précise ; le packager fournit les sources modifiées et la recette. Aucun fork public melonDS visible n'a été identifié dans la provenance du projet. | Cette livraison de sources ne démontre pas la condition de fork visible de Foundation. |
| Dépendances | Notices Python, Qt/PySide, PyInstaller, Randomizer et JDK ; inventaire MSYS2 `dependency-sources.json`, licences et annexe des sources melonDS. Certaines entrées sont `custom` et nécessitent leurs textes complets. | Conserver les notices, sources et inventaires ; ne pas attribuer les DLL tierces à PCE. L'éligibilité de chaque licence doit être confirmée dans un dossier Foundation. |
| Construction | Recettes locales, versions épinglées, inventaires SHA-256 ; aucune CI de signature suivie identifiée. | La reproductibilité binaire et une provenance de build acceptée par Foundation ne sont pas établies. |

Les références locales sont `tools/package_melonds.py`, `tools/prepare_melonds_source.py`,
`native/melonds/`, `packaging/windows/THIRD-PARTY-NOTICES.txt` et
`app/services/melonds_runtime.py`. La liste de confiance des manifestes melonDS
n'est pas modifiée par cette préparation.

## Conditions SignPath Foundation

Les [conditions officielles](https://signpath.org/terms) exigent une licence OSS
approuvée par l'OSI pour les composants, un projet maintenu, publié et documenté.
La signature Foundation concerne les binaires propres au projet. Un fork modifié
doit notamment être visible, reposer sur des branches amont habituellement
signées, et respecter les obligations de revue ; l'amont doit publier des builds
signés. Les bibliothèques tierces non signées peuvent être incluses, mais cela
n'autorise pas PCE à les signer comme ses propres binaires. MFA, responsabilités
de revue et approbation des demandes font également partie des conditions.

Le paquet officiel Windows x64 melonDS 1.1 examiné contient un `melonDS.exe`
sans table de certificats PE (offset et taille nuls), sans catalogue dans le ZIP.
Empreintes constatées : ZIP `9f3f8a244103be20b5b657af5b0ed1b2a66bb20a7181476a6d294c9a53d4f8c8` ;
EXE `04738277ba1d7ea0b7408608755d746193a68a9bfa628e2759140a9f2d5ab109`.
Cela ne démontre donc pas l'amont signé requis. Références :
[release 1.1](https://github.com/melonDS-emu/melonDS/releases/tag/1.1),
[licence de la révision utilisée](https://github.com/melonDS-emu/melonDS/blob/b86390e4428bf38ce4c1ce0e9ca446d6d25955e8/LICENSE).

**Déduction de cet audit : Foundation n'est pas une solution acquise pour ce
lot.** Les lacunes de licence PCE, de fork/provenance et d'amont signé précèdent
même l'examen individuel du dossier. L'acceptation finale appartient à Foundation.
Aucune demande n'a été envoyée. Si cette voie est retenue après résolution de ces
points, présenter le dépôt, les licences et le périmètre exact des binaires au
[portail de candidature](https://signpath.org/apply) ; ne pas annoncer leur acceptation.

## Fournisseurs et statut du propriétaire

| Solution | Situation pour un particulier en France |
| --- | --- |
| Microsoft Artifact Signing Public Trust | La documentation actuelle limite les particuliers aux États-Unis et au Canada. L'admission d'organisations européennes ne s'applique pas au statut déclaré. [Conditions Microsoft](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart). |
| Certum Standard Code Signing | Offre explicitement destinée aux particuliers ou sociétés, avec option cloud. Candidat à confirmer pour le dossier français et le périmètre des binaires avant achat. [Offre](https://www.certum.eu/en/code-signing-certificates/). |
| SSL.com IV Code Signing | Offre pour développeurs individuels, sans entreprise requise, utilisable avec eSigner/HSM. Confirmer pays, validation et coût total auprès du fournisseur. [Offre IV](https://www.ssl.com/products/software-integrity/code-signing/). |

La piste proposée est **Certum Standard Code Signing dans le cloud**, sous réserve
de confirmation du dossier et du devis ; SSL.com IV constitue une alternative.
L'offre Certum Open Source ne doit pas être choisie en supposant la licence PCE
résolue. Aucun abonnement, certificat, compte ni achat n'a été créé.

La démarche personnelle et les commandes sont décrites dans
[le guide opérateur](windows-signing.md). Le contrôle local `Valid` ne prouve pas
à lui seul la reconnaissance du fournisseur par Smart App Control. Microsoft
demande un certificat émis par un fournisseur de confiance ; la recette réelle
reste nécessaire. [Documentation Microsoft SAC](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control).

## Preuves locales, sans modification des anciens builds

Les rapports privés sont sous `runtime/signing-20261122/`, exclus de Git et des
ZIP publics. L'audit du composant natif constate **1 EXE et 49 DLL non signés**.
L'audit initial du build B constate **282 PE** : 223 signatures embarquées valides,
8 résultats de catalogue Windows et 51 fichiers non signés (PCE et le composant
melonDS). Le contrôle complémentaire des **huit signatures embarquées** a réussi
avec SignTool ; `windows-authenticode-audit-embedded.json` conserve cette preuve
séparée. Le lot demeure bloqué par les 51 fichiers non signés. Ces lectures
n'exécutent aucun de ces programmes.

Le registre a été lu sans écriture : `VerifiedAndReputablePolicyState = 1`.
Aucune modification de Smart App Control ni ajout dans un magasin de confiance
n'a été réalisé. Les tests de la chaîne utilisent des fixtures synthétiques et
des frontières fournisseur simulées ; ils ne constituent pas une signature réelle.

Le 23 novembre, **156 tests ciblés passent** (signature, packagers, distribution,
vérification ZIP, mise à jour de composant et bibliothèque). Le rapport privé
`preservation-20261123.json` confirme les 19 fichiers protégés identiques à la
référence initiale : SHA-256, taille, date de modification et identité du fichier.
Aucune partie ou sauvegarde personnelle n'a été ouverte ou modifiée par ces
contrôles. Aucun jeu réel n'a été lancé pendant cette préparation.
