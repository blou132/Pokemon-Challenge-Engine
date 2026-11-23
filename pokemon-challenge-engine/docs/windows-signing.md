# Préparer une livraison Windows signée

**État au 23 novembre 2026 : préparation testée, fournisseur non configuré,
aucune nouvelle signature obtenue.** Smart App Control reste actif. Le ZIP
historique n'est pas remplacé. L'exécution réelle de melonDS et la recette
sauvegarde/reprise du futur ZIP restent à effectuer après signature reconnue.
Voir [l'audit d'éligibilité](windows-signing-eligibility-2026-11-22.md).

## Démarche personnelle nécessaire

1. Consulter [Certum Standard Code Signing](https://www.certum.eu/en/code-signing-certificates/)
   avec stockage cloud SimplySign. Avant paiement, faire confirmer : particulier
   résidant en France, certificat de signature de code reconnu sous Windows,
   prise en charge de SignTool et de l'horodatage, droit de signer le melonDS
   GPL modifié et les copies des DLL redistribuées, nombre d'opérations inclus
   et prix total. Le composant natif actuel compte 50 PE non signés. Aucune
   admission individuelle n'est présumée. Une alternative est
   [SSL.com IV avec eSigner](https://www.ssl.com/products/software-integrity/code-signing/).
2. Après choix et accord sur le coût, créer personnellement le compte fournisseur
   au nom légal exact. Pour Certum Standard, la procédure comporte une vérification
   d'identité et, pour un particulier, un justificatif d'adresse. Transmettre
   ces documents uniquement dans le portail du fournisseur, pas dans Git ou
   dans une conversation. [Pièces et procédure Certum](https://support.certum.eu/en/code-signing-required-documents/).
3. Après émission, activer SimplySign et installer ses applications officielles
   mobile et Desktop sur le poste de signature. La clé reste dans le service ;
   l'application Desktop donne accès au certificat pour les outils Windows.
   [Activation](https://support.certum.eu/en/how-to-activate-code-signing-simplysign/),
   [applications officielles](https://support.certum.eu/en/installation-of-the-simplysign-applications/),
   [signature avec SignTool](https://support.certum.eu/en/signing-the-code-using-tools-like-signtool-and-jarsigner-instruction/).
4. Rendre disponibles le certificat public et son empreinte, le chemin du
   SignTool officiel du SDK Windows, l'URL d'horodatage approuvée et les instructions
   du fournisseur. Conserver mots de passe, codes temporaires, clés et jetons
   dans les mécanismes d'authentification du fournisseur. Autoriser personnellement
   la session de signature et le lot examiné. Aucun secret n'est requis dans le dépôt.

L'achat, la vérification d'identité et l'approbation du lot nécessitent l'action
du propriétaire parce qu'ils engagent son identité et son compte. Ils ne peuvent
pas être remplacés par un certificat de test. Si le fournisseur impose un autre
outil, adapter sa commande documentée au contrat ci-dessous, puis valider ce
premier lot réel. Aucun contact fournisseur n'a été envoyé automatiquement.

## Contrat de signature

Les deux packagers acceptent `--signing-config CHEMIN --require-signing`.
L'option stricte refuse une configuration manquante avant construction.
Sans ces options, les builds de développement historiques restent non signés.
Les sorties doivent être **nouvelles**, hors des dossiers personnels : ne jamais
signer dans un ancien ZIP extrait, une installation ou une aventure.

Placer les configurations privées, par exemple, dans
`%LOCALAPPDATA%\PCE-Signing\`, hors du dépôt, de la bibliothèque et des builds.
La commande est une liste d'arguments, exécutée sans shell, avec un seul argument
`{file}` remplacé par le chemin absolu d'une copie à signer. Elle doit terminer
la signature et l'horodatage **sur place**, sans ajouter de fichiers au staging,
et retourner zéro uniquement après succès. Aucun secret dans ces arguments.

Gabarit **volontairement non exécutable** à compléter après émission du certificat :

```json
{
  "schema_version": 1,
  "command": [
    "C:/CHEMIN-DU-SDK/x64/signtool.exe",
    "sign", "/sha1", "EMPREINTE_REELLE_DU_CERTIFICAT_EMIS",
    "/fd", "SHA256", "/tr", "URL_RFC3161_CONFIRMEE_PAR_LE_FOURNISSEUR",
    "/td", "SHA256", "{file}"
  ],
  "files": ["melonDS.exe", "AJOUTER_CHAQUE_DLL_NON_SIGNEE.dll"],
  "signer_thumbprints": ["EMPREINTE_REELLE_DU_CERTIFICAT_EMIS"],
  "timeout_seconds": 600
}
```

L'empreinte attendue est celle du certificat feuille réellement émis, 40 chiffres
hexadécimaux (identifiant SHA-1 du certificat ; les fichiers sont signés en
SHA-256). Le gabarit n'utilise pas de faux certificat ou d'empreinte de confiance.
Les options et le stockage du certificat doivent correspondre à l'outil fourni.
[Référence Microsoft SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool).

Chaque cible est explicitement relative au staging, avec `/` comme séparateur.
La liste est arrêtée après audit, pas par un glob de signature récursif. Le
contrôle refuse liens/jonctions, hardlinks, données de jeux et modifications
hors cibles. Les sorties privées de la commande fournisseur ne sont pas journalisées.
Le hook est un programme de confiance de l'opérateur, pas une sandbox ; il doit
respecter ce contrat et ne recevoir aucun chemin de ROM ou de sauvegarde.

## Ordre du lot natif puis Windows

1. Recompiler melonDS depuis la révision et les modifications examinées. Préparer
   une configuration native avec ses cibles autorisées. Conserver les notices,
   sources correspondantes et annexe de dépendances.
2. Exécuter le packager natif vers un nouveau dossier avec les deux options de
   signature. Il copie EXE/DLL, signe les copies, vérifie tous les PE, puis écrit
   `signature-verification.json`, `pce-bridge.json` et `component-manifest.json`
   à partir des octets définitifs.
3. Examiner les signatures, les fichiers modifiés et le nouveau SHA-256 de
   `pce-bridge.json`. Son ajout à la liste de confiance dans
   `app/services/melonds_runtime.py` doit être une modification de code revue.
   Aucun ajout automatique ni acceptation générale des manifestes signés.
4. Préparer une configuration Windows distincte pour PCE et les éventuelles
   dépendances `_internal` qui nécessitent une signature autorisée. Conserver
   les signatures upstream valides. Le lot historique possède des exécutables
   Java déjà signés ; tout nouveau composant tiers doit également passer le
   contrôle avant inclusion. Ne jamais modifier leurs octets après leurs manifestes.
5. Lancer le builder Windows vers un nouveau dossier avec le composant signé.
   Les arbres `third-party` et `application-source` sont immuables à cette étape.
   Une DLL tierce encore non signée fait échouer la livraison stricte : corriger
   sa provenance ou son packager avant de réassembler, sans retoucher le composant
   inventorié. Après signature des copies PCE, le builder vérifie tous les PE,
   crée le rapport, le manifeste de distribution, le ZIP, puis son SHA-256.

Exemples de commandes à préparer avec des chemins réels et de **nouvelles sorties**,
depuis le dossier `pokemon-challenge-engine/` et le venv de build épinglé :

```powershell
python -m tools.package_melonds $sourceMelonds $msys $nouveauComposant --signing-config $configNative --require-signing
$env:PYTHONPATH = (Get-Location).Path
python packaging/windows/build_windows.py --output $nouveauBuild --component $nouveauComposant --component $composantRandomizer --qt-sources $sourcesQt --signing-config $configWindows --require-signing
```

Une erreur conserve le staging pour diagnostic et empêche la finalisation du ZIP.
Une sortie partielle ne doit jamais être publiée ni réutilisée comme ancien build.
Les scripts n'effectuent aucune publication réseau.

## Vérification Windows et essai final

`Get-AuthenticodeSignature` doit retourner `Valid`. Pour chaque nouvelle cible,
le signataire doit être celui configuré et un horodatage doit exister. Tous les
autres PE sont également vérifiés. PowerShell peut privilégier un catalogue local,
même en présence d'une signature embarquée : pour ces dépendances seulement,
le SDK installé est appelé avec `signtool verify /pa /all /q`, sans recherche de
catalogue. Le certificat indiqué par PowerShell reste celui du catalogue ; il
n'est jamais attribué à la signature embarquée. Une nouvelle cible qui ne permet
pas de vérifier son propre signataire est refusée. [Comportement PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-authenticodesignature).

Le SDK est recherché dans `Program Files (x86)/Windows Kits/10/bin/*/x64`, pas
dans `PATH`. S'il manque pour ce contrôle complémentaire, la vérification échoue.
Une confiance Windows locale valide n'est pas une certification indépendante
du fournisseur par Microsoft. Le contrôle ne crée ni certificat, ni confiance
locale, ni exception de sécurité. Les scripts VBS optionnels et les sources
ne sont pas couverts par ce contrôle des PE ; ne pas annoncer leur validation.

Après obtention du lot signé, procéder dans cet ordre :

```powershell
python packaging/windows/verify_windows_bundle.py --zip $zipSigne --extract-to $extractionNeuve --report $rapportInventaireNeuf
python -m tools.windows_signing --audit-root $racineExtraite --report $rapportAuthenticodeNeuf
```

`$racineExtraite` désigne le sous-dossier `Pokemon-Challenge-Engine` créé dans
`$extractionNeuve`, pas l'archive ZIP. Garder l'annexe des sources avec le lot.

Le rapport Authenticode doit être nouveau et hors de l'arbre contrôlé. Son code
de sortie vaut zéro si tous les PE passent, deux sinon. L'audit est en lecture
seule et compare les fichiers avant/après. Tous ses rapports conservent
`smart_app_control_execution_verified: false` : cette affirmation ne peut venir
que du compte rendu de l'essai réel suivant.

Lire et consigner l'état SAC actif ; lancer l'EXE extrait, vérifier le processus
melonDS réellement démarré et son chemin signé. Utiliser uniquement une nouvelle
aventure de validation séparée, créée depuis la bibliothèque permanente par
`RomLibraryService`. Vérifier les neuf archives, maîtresses et le manifeste avant
et après. Effectuer une sauvegarde, fermer les seuls processus de l'essai,
relancer l'application, reprendre la même aventure et vérifier son état restauré.
Consigner heures, versions, hashes et événements CodeIntegrity, y compris tout
blocage. Les parties utilisées par le propriétaire restent intactes.

Le compte rendu n'est réussi qu'après cette exécution réelle avec Smart App
Control actif et une reprise démontrée. Les tests simulés, une signature `Valid`
ou la seule création du ZIP ne suffisent pas. Aucune fusion dans `main` n'est
prévue par cette procédure.
