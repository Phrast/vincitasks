# Rapport de TP – CI/CD M1

Nom(s) : Nicolas (trinôme)
Dépôt : https://github.com/Phrast/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

Travail en trinôme : chacun a son propre dépôt, et les deux autres membres (`@atu0601`,
`@skyx95100-pixel`) y sont collaborateurs et Code Owners.

### Règles de protection de `main`

Ruleset actif sur la branche par défaut :

| Règle | Risque couvert |
|---|---|
| Require a pull request before merging | Plus aucun push direct de code non relu ni testé sur `main`. |
| Required approvals : 1 | Un second regard repère bugs, tests manquants ou secrets avant la fusion. |
| Dismiss stale approvals | Du code ajouté après une approbation ne peut pas passer sans nouvelle revue. |
| Require review from Code Owners | Chaque fichier est validé par un responsable déclaré dans `CODEOWNERS`. |
| Require conversation resolution | Aucune remarque de revue ne peut être ignorée. |
| Restrict deletions | La branche de production ne peut pas être supprimée. |
| Block force pushes | L'historique de `main` ne peut pas être réécrit. |
| Bypass list vide | Personne, administrateur compris, ne peut contourner ces règles. |
| Require status checks to pass (3 checks) | Impossible de fusionner du code qui casse le lint ou les tests. |
| Require branches to be up to date | Les tests ont tourné sur la dernière version de `main` : deux PR vertes séparément ne peuvent pas la casser une fois combinées. |

`CODEOWNERS` et le modèle de PR ont été ajoutés par la PR #1. Les trois membres sont Code Owners de
`.github/workflows/` : si le propriétaire du dépôt l'était seul, ses propres PR sur la CI seraient
bloquées, car GitHub interdit à l'auteur d'une PR de l'approuver.

### Preuve du refus de push direct

Le push direct sur `main` est refusé (`GH013` : *Changes must be made through a pull request*).

![Push direct sur main refusé](captures/jour1-push-refuse.png)

### PR « priorite » (PR #2)

Nouveau champ `priorite` (`basse`, `normale`, `haute` ; `normale` par défaut). Une valeur invalide
est refusée avec un code 400. Trois tests ont été ajoutés, et les 9 tests passent.

### Premier pipeline CI

Le workflow `.github/workflows/ci.yml` (PR #4) se lance à chaque push et à chaque PR vers `main`.
Avec des permissions en lecture seule, il installe les dépendances, puis lance `ruff check .` et
`pytest`.

| Mesure | Durée |
|---|---|
| Durée totale du job | 8 s |
| Étape `pip install` | 3 s |

![Pipeline au vert](captures/jour1-pipeline-ci-vert.png)

### Analyse de l'échec volontaire

`test_health` a été modifié pour attendre `"ko"` dans une PR dédiée. Le job a échoué en **15 s**, et
la cause apparaît à la fin des logs de l'étape `pytest` :

`FAILED tests/test_tasks.py::test_health - AssertionError: assert 'ok' == 'ko'`

L'API renvoie bien `ok` : c'est le test qui était faux. Après un `git revert`, le pipeline est
repassé au vert, puis la PR a été fermée sans fusion.

![Échec du pipeline](captures/jour1-pipeline-ci-failed.png)

**Pourquoi ce délai compte :** moins d'une minute après le push, le développeur sait que son
changement casse un test. Il a encore le code en tête, donc la correction est rapide et peu coûteuse.
L'erreur est arrêtée avant la fusion : elle ne bloque pas le reste de l'équipe et n'atteint pas la
production. À l'inverse, un pipeline lent finit par être ignoré ou contourné.

### Pipeline industrialisé

Depuis la PR #7, le workflow comporte :

- un job **Lint (ruff)** ;
- un job **Tests** qui dépend du lint (`needs: lint`) et tourne en matrice sur Python 3.11 et 3.12 ;
- l'archivage du rapport JUnit de chaque version (`upload-artifact@v4` avec `if: always()`) ;
- le cache pip, l'annulation des exécutions obsolètes (`concurrency`) et le badge CI dans le README.

### Mesures du cache pip

L'exécution n° 8 a été lancée deux fois sur le même commit de `main` : seul l'état du cache change.
La valeur sans cache est la moyenne des six exécutions du TP 1B.

| `pip install` | Python 3.11 | Python 3.12 |
|---|---|---|
| Sans cache (TP 1B) | – | 4,5 s (de 3 à 7 s) |
| Avec cache, 1er passage (cache vide, puis sauvegardé) | 3 s | 3 s |
| Avec cache, 2e passage (cache restauré) | 4 s | 2 s |

![Cache restauré au second passage](captures/jour1-cache.png)

Le gain est négligeable. Le cache pip ne conserve que les paquets téléchargés (environ 15 Mo) : il
faut toujours les installer. Et la restauration de l'archive prend elle-même 1 à 2 s, à peu près le
temps de télécharger ces paquets depuis PyPI sur le réseau de GitHub. L'écart entre deux exécutions
sans cache (de 3 à 7 s) dépasse d'ailleurs ce gain. Le cache deviendra utile quand le projet aura
beaucoup plus de dépendances, ou des dépendances plus lourdes.

### Pipeline obligatoire avant fusion

Deux règles ont été ajoutées au ruleset (voir le tableau plus haut) : les checks `Lint (ruff)`,
`Tests (Python 3.11)` et `Tests (Python 3.12)` doivent passer, sur une branche à jour. Preuve : la
PR #8, qui contient un test cassé, ne peut pas être fusionnée, alors qu'elle a reçu deux
approbations.

![PR en échec bloquée](captures/jour1-pr-bloquee.png)

### Difficultés rencontrées

Plusieurs de nos commits ne respectent pas le format Conventional Commits. Comme `main` est protégée
contre le push forcé, cet historique ne peut plus être corrigé. Nous vérifions désormais le format
des commits avant d'ouvrir une PR.

## Jour 2 – Build, versionnement et déploiement continu

### Image Docker

Le `Dockerfile` (PR #10) est multi-stage. L'étape `build` installe les dépendances dans `/install`, et
l'image finale, en `python:3.12-slim`, ne copie que ce résultat. L'application tourne :

- avec l'utilisateur non root `vincitasks` (UID 10001), le code restant en lecture seule ;
- sous gunicorn, sur le port 8000 ;
- avec la version passée au build (`ARG APP_VERSION`, recopiée dans l'environnement) ;
- avec sa base SQLite dans `/tmp`.

Un `HEALTHCHECK` appelle `/health` en Python, car l'image slim ne contient pas `curl`.

| Image de base | Taille sur disque | Taille compressée |
|---|---|---|
| `python:3.12-slim` | 196 Mo | 47,3 Mo |
| `python:3.12` | 1,62 Go | 416 Mo |

![Comparaison des tailles d'images](captures/jour2-tailles-images.png)

L'image slim est environ huit fois plus légère : elle ne contient ni compilateurs, ni en-têtes de
développement, ni documentation. Elle se télécharge et se déploie donc plus vite. Et avec moins de
paquets installés, elle présente moins de failles de sécurité possibles.

### Publication sur GHCR

Le workflow `cd.yml` (PR #11) se déclenche à chaque push sur `main` et sur les tags `v*.*.*`. Son job
`image` :

- n'a que les permissions `contents: read` et `packages: write`, tout le reste étant interdit par
  défaut (`permissions: {}`) ;
- se connecte à ghcr.io avec le jeton automatique `GITHUB_TOKEN`, donc sans aucun secret en clair ;
- calcule les tags `sha-…` et `1.0.0` avec `metadata-action` ;
- passe la version au build (`APP_VERSION`) ;
- utilise le cache de build GitHub Actions (`type=gha`).

Le tag `v1.0.0` a produit une image étiquetée `1.0.0` et `sha-acc0ed3`. Une fois lancée, elle répond
`{"status":"ok","version":"1.0.0"}`.

![Package vincitasks sur GHCR](captures/jour2-package-ghcr.png)

**Digest de l'image 1.0.0 :**
`sha256:b4226478be8f5c9cf8e530fd7c28e033db93315ef2a8710fdb26221e0c7f7e86`

**Tag ou digest :** un tag comme `1.0.0` est une étiquette lisible mais modifiable, que l'on peut
republier vers une autre image. Le digest est l'empreinte SHA-256 du contenu de l'image : il est
immuable et garantit que l'image déployée est exactement celle qui a été construite et testée.

### Déploiement continu en recette puis en production

Deux environnements GitHub ont été créés :

| Environnement | Protection | Branches et tags autorisés |
|---|---|---|
| `recette` | Aucune : le déploiement est automatique. | `main`, `v*` |
| `production` | Approbation de `@atu0601` ou de `@skyx95100-pixel`. L'auto-approbation est interdite et les administrateurs ne peuvent pas contourner la règle. | `main`, `v*` |

Le workflow `cd.yml` (PR #13, corrigée par la PR #14) enchaîne trois jobs :

1. **`image`** construit et publie l'image. Il transmet aux jobs suivants la version et la référence par
   digest `ghcr.io/phrast/vincitasks@sha256:…`, avec le nom passé en minuscules comme l'exige ghcr.io.
2. **`deploy-recette`** lance cette référence avec `scripts/deploy.sh`. Ensuite, `scripts/smoke-test.sh`
   interroge `/health` jusqu'à 20 fois et vérifie que la version renvoyée est bien celle attendue.
3. **`deploy-production`** ne démarre qu'après la réussite de la recette et l'approbation d'un relecteur.
   Il exécute les mêmes scripts, puis écrit un résumé (image, version, commit, auteur) dans
   `$GITHUB_STEP_SUMMARY`.

Les jobs de déploiement n'ont que deux permissions : `contents: read`, pour récupérer les scripts, et
`packages: read`, pour télécharger l'image. Le fichier `.gitattributes` force des fins de ligne LF
pour les fichiers `.sh` : avec les fins de ligne Windows, bash échouerait sur le runner Linux.

**Exécution n° 5** (fusion de la PR #14, commit `e849b90`) :

| Étape | Durée |
|---|---|
| Image Docker | 19 s |
| Déploiement recette | 16 s |
| Attente de l'approbation production | 2 min 12 s |
| Déploiement production | 13 s |

Le même digest a été déployé en recette puis en production :
`ghcr.io/phrast/vincitasks@sha256:29bca667dac4ae9e2d1e0f596351b9ceb70b364b29de970142c15690e328bcd4`
(version `sha-e849b90`). La production a donc reçu exactement l'image validée en recette.
L'approbation a été donnée par `@atu0601`. `@Phrast`, à l'origine de l'exécution, ne pouvait pas
donner sa propre approbation.

![Production en attente d'approbation](captures/jour2-attente-approbation.png)

![Déploiement en production réussi](captures/jour2-deploiement-production.png)

![Résumé du déploiement en production](captures/jour2-resume-deploiement.png)

Dans les logs du test de fumée, la première requête échoue (`Connection reset by peer`) parce que
gunicorn n'a pas encore fini de démarrer. Le script réessaie deux secondes plus tard et obtient la
bonne version. Sans ces nouvelles tentatives, un déploiement sain aurait été déclaré en échec.

**Difficulté :** la première exécution (n° 4) a échoué. Le script avait été commité sous le nom
`deplou.sh` (faute de frappe), et l'étape `bash scripts/deploy.sh` s'est arrêtée avec le code 127
(fichier introuvable). Comme la production dépend de la recette (`needs`), elle n'a jamais démarré :
le défaut n'a atteint aucun environnement exposé. Le fichier a été renommé par la PR #14. Les commits
des PR #13 à #16 n'ont toujours pas de préfixe Conventional Commits.

### Release v1.1.0

Un job `release` a été ajouté à `cd.yml` (PR #16). Il ne s'exécute que sur les tags `v…`, et seulement
après la réussite de la production. Il est le seul job à avoir la permission `contents: write`, et il
crée la release avec `gh release create --generate-notes --verify-tag`. Comme il ne fait pas de
checkout, `GH_REPO` indique à `gh` le dépôt sur lequel travailler.

Le tag `v1.1.0` a déclenché toute la chaîne : image `1.1.0`, recette, approbation de la production,
puis publication de la release (le 2 décembre à 11 h 55), avec des notes générées à partir des PR.

![Release v1.1.0 publiée](captures/jour2-release-v1.1.0.png)

**Pourquoi un incrément mineur :** la 1.1.0 apporte le champ `priorite`, une fonctionnalité nouvelle
et rétrocompatible. Le champ est facultatif et vaut `normale` par défaut. Un client de la 1.0.0
continue donc de fonctionner sans modification : il reçoit simplement un champ de plus dans les
réponses. Ce n'est pas un correctif (PATCH), et rien ne casse l'API existante (MAJOR).

Dans notre dépôt, le tag `v1.0.0` a été posé au jour 2, après la fusion de `priorite` (PR #2). Les
notes générées de la v1.1.0 ne listent donc que les PR #12 à #16 : la chaîne de livraison et le
rapport, sans changement de l'API.

### Retour arrière et exercice d'incident

Le workflow `rollback.yml` se lance à la main (`workflow_dispatch`), avec une entrée `version`
obligatoire. Il :

- s'exécute dans l'environnement `production`, donc avec la même approbation obligatoire ;
- tire l'image `ghcr.io/phrast/vincitasks:<version>` et échoue explicitement si elle n'existe pas ;
- déploie ensuite son **digest**, et non le tag, puis lance le test de fumée sur cette version ;
- reçoit l'entrée via une variable d'environnement, pour éviter toute injection dans le script.

**Scénario :** la 1.1.0 est déclarée défectueuse, il faut revenir à la 1.0.0. Le retour arrière a été
approuvé par `@atu0601`. Horodatages relevés par GitHub :

| Étape | Heure |
|---|---|
| Décision et lancement de *Rollback production* (version `1.0.0`) | 11:58:24 |
| Approbation reçue, début du job | 11:58:54 |
| Image 1.0.0 tirée | 11:59:02 |
| Conteneur redémarré par digest | 11:59:05 |
| Test de fumée réussi (`"version":"1.0.0"`) | 11:59:07 |

L'heure de décision n'a pas été notée à part : la mesure commence au lancement du workflow.

**Temps de restauration mesuré : 43 s.** L'image restaurée est
`ghcr.io/phrast/vincitasks@sha256:b4226478…7e86`, exactement le digest de la 1.0.0 relevé au moment
de sa publication.

![Retour arrière vers la 1.0.0](captures/jour2-rollback.png)

**Analyse :** environ 70 % du temps (30 s) est passé à attendre l'approbation humaine. L'approbateur
avait été prévenu à l'avance : dans un incident réel, cette attente se compterait plutôt en minutes.
Le travail technique, lui, ne prend que 13 s : démarrage du job, téléchargement de l'image,
redémarrage et test de fumée.

Deux pistes pour réduire ce temps :

1. **Retour arrière automatique :** si le test de fumée échoue après un déploiement, le job redéploie
   aussitôt le digest précédent (`if: failure()`). Ni décision ni approbation n'est alors nécessaire,
   puisque l'image restaurée a déjà été validée en production.
2. **Déploiement blue/green :** l'ancienne version reste démarrée à côté de la nouvelle. Revenir en
   arrière consiste alors à rebasculer le trafic : il n'y a plus d'image à télécharger ni de conteneur
   à démarrer, et la bascule prend quelques secondes.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

### Inventaire des secrets

`gitleaks git -v` (gitleaks 8.30.1) a analysé les 21 commits de l'historique et trouvé une fuite :

| Fichier et ligne | Règle gitleaks | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|
| `app/config.py:10` (commit `445bee7`) | `generic-api-key` | Vrai secret | `STORAGE_SECRET_ACCESS_KEY` : clé secrète d'accès au stockage objet. Ses 40 caractères aléatoires correspondent au format d'une clé secrète AWS. Elle donne accès aux données et doit être révoquée. |

`bandit -r app wsgi.py` lève deux alertes **B105** (*hardcoded password string*). Comparaison des deux
outils sur les trois valeurs en dur de `app/config.py` :

| Ligne | Variable | gitleaks | bandit |
|---|---|---|---|
| 8 | `SECRET_KEY` (clé de signature Flask) | non détecté | B105 |
| 9 | `STORAGE_ACCESS_KEY_ID` (identifiant de clé) | non détecté | non détecté |
| 10 | `STORAGE_SECRET_ACCESS_KEY` (clé secrète) | `generic-api-key` | B105 |

Les deux outils ne trouvent pas les mêmes choses, parce qu'ils ne cherchent pas de la même façon :

- **gitleaks** reconnaît des *formats* de secrets : des expressions régulières par fournisseur,
  complétées par un seuil d'entropie. Il analyse tous les fichiers et **tout l'historique** Git.
  - Il écarte `SECRET_KEY`, dont la valeur contient le mot « super » : ce mot figure dans la liste
    des mots courants que la règle générique rejette.
  - Il ne reconnaît pas l'identifiant `AKIA…` comme une clé AWS : il contient les chiffres 0 et 1,
    absents de l'alphabet des vraies clés (A-Z et 2-7).
- **bandit** analyse le code Python actuel, sans l'historique. La règle B105 signale une chaîne
  littérale affectée à une variable dont le **nom** évoque un mot de passe ou un secret (`secret`,
  `password`, `token`…). Elle trouve donc `SECRET_KEY` quelle que soit sa valeur, mais pas
  `STORAGE_ACCESS_KEY_ID`.

Aucun des deux outils ne voit la ligne 9. Ces outils sont complémentaires et ne remplacent pas la
relecture humaine. L'identifiant de clé forme une paire avec la clé secrète : il sera remplacé en
même temps qu'elle.

### Procédure de remédiation (si ces secrets étaient réels)

Le dépôt est public : un secret poussé doit être considéré comme **compromis dès sa publication**,
car des robots analysent GitHub en continu. La PSSI (R1) impose sa révocation sous 24 heures.

1. **D'abord, révoquer et remplacer**, avant même de toucher au code :
   - désactiver la paire de clés de stockage chez le fournisseur et en créer une nouvelle ;
   - générer une nouvelle `SECRET_KEY`, ce qui invalide les sessions signées avec l'ancienne ;
   - ranger les nouvelles valeurs uniquement dans les secrets GitHub de l'environnement concerné.

   Supprimer le secret du code sans le révoquer ne protège de rien.
2. **Redéployer** l'application avec les nouvelles valeurs, puis vérifier que l'ancienne clé est
   bien refusée.
3. **Retirer les valeurs du code** : la configuration les lit dans l'environnement.
4. **Prévenir :**
   - le RSSI, pour déclarer l'incident ;
   - le responsable du compte de stockage ;
   - l'équipe, pour que chacun mette à jour ses environnements ;
   - le DPO si des données personnelles ont pu être lues. Une violation de données se notifie à la
     CNIL sous 72 heures.
5. **Chercher un usage frauduleux**, du commit `445bee7` jusqu'à la révocation :
   - dans les journaux d'accès du fournisseur (CloudTrail pour AWS) : appels depuis des adresses IP
     ou des régions inconnues, téléchargements massifs, création de ressources ;
   - sur la facturation, à la recherche de pics anormaux ;
   - dans les journaux de l'application, à la recherche de sessions signées suspectes.
6. **Empêcher la récidive :** gitleaks en CI et en pre-commit, et protection des pushes par GitHub.

**Faut-il réécrire l'historique Git ?** Non, pas dans notre cas.

- **Avantage de la réécriture :** le secret disparaît des futurs clones, et les scanners cessent de
  le signaler.
- **Risques :**
  - il faut forcer un push sur `main`, ce que notre ruleset interdit : il faudrait une dérogation
    (R8) ;
  - tous les SHA changent : les tags `v1.0.0` et `v1.1.0`, les images `sha-…` et les liens des PR ne
    correspondent plus ;
  - chaque membre doit recloner le dépôt.
- **Ce que cela ne résout pas :** le secret a déjà pu être copié, dans des forks, des clones, des
  caches ou des archives, et GitHub garde les anciens commits accessibles par leur SHA. Seule la
  révocation rend le secret inutilisable.

Nous ne réécrivons donc pas l'historique : les secrets sont révoqués, et l'empreinte de celui que
détecte gitleaks est déclarée dans `.gitleaksignore` (voir plus bas).

### Externalisation des secrets

- `app/config.py` lit maintenant les trois valeurs dans l'environnement
  (`os.environ.get("NOM", "")`). bandit ne lève plus d'alerte B105, et les 9 tests passent.
- `SECRET_KEY` est un secret de l'environnement GitHub `production`. L'étape de déploiement le reçoit
  par `env:`, dans `cd.yml` mais aussi dans `rollback.yml` : sans cela, une version restaurée
  démarrerait sans clé. `scripts/deploy.sh` le passe au conteneur avec `-e SECRET_KEY`, sans valeur.
  Docker reprend alors celle de l'environnement du job, qui n'apparaît ni dans la commande ni dans
  les journaux.

### Détection des secrets en CI et en pre-commit

**En CI.** `security.yml` lance gitleaks à chaque push et à chaque PR vers `main`. Le job est passé au
vert sur la PR #18, mais il **échoue** quand on le lance à la main (run Security #3) :

![Analyse gitleaks de tout l'historique en échec](captures/jour3-gitleaks-historique.png)

Le job échoue alors que les secrets ont été retirés du code. En effet, les retirer a créé un nouveau
commit, mais le commit `445bee7` contient toujours la clé, et tout le monde peut la lire dans
l'historique. Sur un push ou une PR, gitleaks-action n'analyse que les nouveaux commits : c'est
pourquoi la PR passait. Lancé à la main, il analyse tout l'historique. Le workflow garde donc deux
déclencheurs qui analysent tout l'historique : `workflow_dispatch`, et une exécution chaque lundi.

La clé étant révoquée, son empreinte est déclarée dans `.gitleaksignore`, avec sa date de
révocation : `445bee7…:app/config.py:generic-api-key:10`. En local, `gitleaks git` passe de 1 fuite à
« no leaks found ». L'exception ne vaut que pour ce commit et cette ligne : un nouveau secret sera
détecté, même dans le même fichier. Après la fusion de la PR #19, l'analyse complète relancée à la main
passe au vert (run Security #19) :

![Analyse gitleaks de tout l'historique au vert](captures/jour3-gitleaks-vert.png)

**En pre-commit.** `.pre-commit-config.yaml` déclare le hook gitleaks, installé par `pre-commit install`.
Un commit contenant un faux jeton `ghp_` suivi de 36 caractères est refusé par la règle `github-pat`.
Le test a été fait sur une branche jetable : le faux jeton n'a jamais été commité.

![Commit refusé par le hook gitleaks](captures/jour3-precommit-refuse.png)

Le hook protège le poste du développeur, mais il se contourne facilement : `git commit --no-verify`,
ou un hook jamais installé. La CI et la protection des pushes de GitHub restent donc nécessaires.
**Secret Protection** et **Push protection** sont activées dans les paramètres du dépôt.

### Durcissement des workflows

| Mesure | Avant | Après |
|---|---|---|
| Droits du jeton | `ci.yml` donnait `contents: read` à tout le workflow | `permissions: {}` dans les 4 workflows, puis les droits nécessaires job par job |
| `actions/checkout` | le jeton restait dans `.git/config` pour les étapes suivantes | `persist-credentials: false` partout : aucun job ne pousse sur le dépôt |
| Version des actions | tags déplaçables (`@v4`) | les 8 actions épinglées par SHA de commit complet, version en commentaire |
| Expressions dans `run:` | aucun `${{ github.event… }}`, mais 5 `${{ needs… }}` ou `${{ steps… }}` dans `cd.yml` | valeurs passées par `env:` |

| Workflow | Job | Droits |
|---|---|---|
| CI | Lint, Tests | `contents: read` |
| CD | Image Docker | `contents: read`, `packages: write` (publier l'image) |
| CD | Déploiements recette et production | `contents: read`, `packages: read` (tirer l'image) |
| CD | Release GitHub | `contents: write` (créer la release) |
| Rollback | Retour arrière | `contents: read`, `packages: read` |
| Security | Secrets | `contents: read`, `pull-requests: read` (lister les commits de la PR) |

- **Épinglage :** quiconque contrôle le dépôt d'une action peut déplacer un tag vers un autre commit.
  C'est arrivé en mars 2025 avec `tj-actions/changed-files` : ses tags ont été redirigés vers un code
  qui affichait les secrets dans les journaux. Une SHA ne change jamais, et Dependabot la tient à jour.
- **Expressions dans `run:` :** `${{ }}` est remplacé dans le texte du script *avant* son exécution.
  Une valeur contenant `"` ou `$(…)` serait donc exécutée. Passée par `env:`, elle reste une simple
  donnée.

Vérification avec **zizmor**, un analyseur de sécurité pour GitHub Actions
(`zizmor --offline .github/workflows/`) : 30 alertes sur `main` (18 hautes, 7 moyennes,
5 informatives), **aucune** après le durcissement. Le CD déclenché par la fusion (run #11) est allé
jusqu'en production avec les actions épinglées.

### Dependabot

`.github/dependabot.yml` vérifie chaque semaine trois écosystèmes :

- `pip` : `requirements.txt` et `requirements-dev.txt` ;
- `github-actions` : il met à jour la SHA épinglée et le commentaire de version ;
- `docker` : l'image de base du `Dockerfile`.

Ses commits sont préfixés `chore(deps)`, pour suivre Conventional Commits.

Dès la fusion, Dependabot a ouvert **13 PR**, que nous ne fusionnons pas pour l'instant :

| Écosystème | PR ouvertes | CI de la PR |
|---|---|---|
| pip | Flask 3.1.3, gunicorn 27.0.1, Jinja2 3.1.6, PyYAML 6.0.4, requests 2.34.2, pytest 9.2.0 | verte, sauf Flask |
| github-actions | gitleaks-action 3.0.0, setup-python 7.1.0, upload-artifact 7.0.2, setup-buildx-action 4.4.1, login-action 4.8.0, build-push-action 7.4.0 | verte |
| docker | `python:3.12-slim` vers `3.15-slim` | verte |

![Onglet Dependabot du graphe des dépendances](captures/jour3-dependabot.png)

Ce que montrent ces PR :

- **La PR Flask échoue** dès `pip install` : Flask 3.1.3 exige Werkzeug 3.1 ou plus, mais
  `requirements.txt` épingle Werkzeug 3.0.3, et pip refuse l'installation. Dependabot met à jour un
  paquet par PR : des dépendances liées doivent être mises à jour ensemble, à la main ou en
  regroupant leurs PR (option `groups`).
- **Une CI verte ne prouve pas tout.** La CI lance les tests sur Python 3.11 et 3.12, mais elle ne
  construit pas l'image et ne lance pas le CD. Les PR qui touchent les actions Docker ou l'image de
  base ne seront donc vraiment testées qu'après la fusion, sur `main`. Plusieurs sont des versions
  majeures (`build-push-action` v6 vers v7, `gitleaks-action` v2 vers v3, Python 3.12 vers 3.15) : il
  faut lire leurs notes de version avant de fusionner.
- **Épingler fige aussi le vieillissement.** Le run Security #19 avertit que `actions/checkout` v4
  et `gitleaks-action` v2 visent Node.js 20, qui est obsolète. Sans Dependabot, les actions épinglées
  ne seraient jamais mises à jour.

### Pipeline de sécurité

`security.yml` lance cinq analyses **en parallèle** (aucun `needs`) à chaque push et à chaque PR vers
`main`, chaque lundi et à la demande. L'exécution hebdomadaire compte : une nouvelle CVE peut toucher
une dépendance que personne n'a modifiée.

| Job | Outil et configuration | Bloquant ? | Règle PSSI |
|---|---|---|---|
| Secrets (gitleaks) | gitleaks sur l'historique Git | oui | R1 |
| SAST (Semgrep) | Semgrep, règles `p/python` et `p/owasp-top-ten`, rapport SARIF publié dans Security › Code scanning | non | R4 |
| SAST (Bandit) | Bandit, alertes de sévérité `medium` ou plus | oui | R4 |
| SCA (pip-audit, Trivy) | pip-audit sur `requirements.txt`, puis Trivy sur le dépôt (HIGH et CRITICAL, avec correctif) | oui | R3 |
| Image (Trivy, SBOM) | Trivy sur l'image construite (mêmes seuils), puis SBOM CycloneDX archivé 90 jours | oui | R5, R6, R10 |

Choix de mise en œuvre :

- **Trivy épinglé sur une version saine.** Le 19 mars 2026, 76 des 77 tags de
  `aquasecurity/trivy-action` ont été redirigés vers un code qui volait les secrets des pipelines
  (avis GHSA-69fq-xp46-6x23). Un workflow qui utilisait l'un de ces tags a exécuté ce code sans
  qu'une seule de ses lignes ait changé. Nous épinglons par SHA la v0.36.0 : c'est une release
  immuable publiée après l'incident, qui installe Trivy v0.70.0 via `setup-trivy` v0.2.6, une version
  déclarée saine par l'avis.
- **Semgrep lancé par `docker run`**, avec une image épinglée par digest : `checkout` et
  `upload-sarif` restent sur le runner. Sans l'option `--error`, Semgrep termine en succès même quand
  il trouve des problèmes : le job est donc non bloquant, comme demandé. L'option `--metrics=off`
  empêche l'envoi de statistiques d'usage à Semgrep.
- **`codeql-action` en v4 plutôt qu'en v3 :** la v3 vise Node.js 20, qui est obsolète.
- **`if: ${{ !cancelled() }}` :** Trivy tourne même si pip-audit a échoué, et le SBOM est produit
  même si l'image contient des vulnérabilités. Sans cela, un job s'arrête à la première erreur et le
  rapport est incomplet.
- **Moindre privilège (R7) :** seul le job Semgrep a un droit en écriture, `security-events: write`,
  pour publier son rapport.

### Contrôles obligatoires et problèmes détectés

Les quatre jobs bloquants sont des contrôles requis sur `main` : `Secrets (gitleaks)`,
`SAST (Bandit)`, `SCA (pip-audit, Trivy)` et `Image (Trivy, SBOM)`. Leur source est fixée à
**GitHub Actions** : une autre application ne peut donc pas publier un faux succès sous le même nom.

![Contrôles requis sur main](captures/jour3-checks-requis.png)

Lancé à la main sur le code actuel (run Security #31), le workflow **échoue** : trois jobs bloquants
sont en échec. Le SBOM est tout de même archivé.

![Run Security #31 en échec](captures/jour3-security-echec.png)

**Code (SAST).** Bandit, qui bloque, et Semgrep, qui produit un rapport, trouvent les trois mêmes
problèmes :

| Fichier | Problème | Bandit | Semgrep |
|---|---|---|---|
| `app/routes.py:68` | Injection SQL : le paramètre `q` de l'URL est concaténé dans la requête | B608, moyenne (CWE-89) | `tainted-sql-string`, Error |
| `app/routes.py:76` | `yaml.load` avec `yaml.Loader` sur le corps de la requête : un document YAML peut instancier des objets Python, donc exécuter du code | B506, moyenne (CWE-20) | `avoid-pyyaml-load`, Error (CWE-502) |
| `wsgi.py:6` | Le serveur de développement écoute sur toutes les interfaces (`0.0.0.0`) | B104, moyenne (CWE-605) | `avoid_app_run_with_bad_host`, Warning |

Semgrep relève aussi trois alertes **`dependabot-missing-cooldown`** (Warning) dans
`.github/dependabot.yml`, aux lignes 5, 14 et 23. Sans délai d'attente, Dependabot propose une
version dès qu'elle est publiée. Or une version malveillante, comme Trivy 0.69.4, est en général
retirée en quelques heures : attendre quelques jours laisse le temps de la repérer.

![Alertes Semgrep dans Code scanning](captures/jour3-code-scanning.png)

Aucun des deux outils ne signale `debug=True` dans `wsgi.py`. Cette option active le débogueur
interactif de Werkzeug, qui permet d'exécuter du code Python depuis le navigateur. Dans l'image,
c'est gunicorn qui démarre et ce bloc ne s'exécute pas, mais il reste dangereux sur un poste exposé.

**Dépendances (SCA).** pip-audit, qui bloque, trouve 13 CVE dans 4 paquets de `requirements.txt`.
Toutes ont un correctif :

| Paquet | Version | CVE | Sévérité (GHSA) | Corrigé à partir de |
|---|---|---|---|---|
| Werkzeug | 3.0.3 | CVE-2024-49766, CVE-2024-49767, CVE-2025-66221, CVE-2026-21860, CVE-2026-27199, CVE-2026-102598 | moyenne | 3.1.9 |
| Jinja2 | 3.1.4 | CVE-2024-56201, CVE-2024-56326, CVE-2025-27516 | moyenne | 3.1.6 |
| requests | 2.31.0 | CVE-2024-35195, CVE-2024-47081, CVE-2026-25645 | moyenne | 2.33.0 |
| Flask | 3.0.3 | CVE-2026-27205 | faible | 3.1.3 |

Trivy ne trouve rien dans le dépôt, car aucune de ces CVE n'est HIGH ou CRITICAL. pip-audit n'a
pas de seuil de sévérité : il bloque donc plus largement que R3, qui ne vise que les CVE HIGH et
CRITICAL. Nous le gardons bloquant, car les correctifs existent.

**Image.** Trivy trouve une vulnérabilité HIGH, dans un paquet Debian de l'image de base et non
dans notre code :

| Paquet | Version | CVE | Sévérité | Corrigé en |
|---|---|---|---|---|
| `libzstd1` (Debian 13.8) | 1.5.7+dfsg-1 | CVE-2026-124851 (fuite d'informations dans Zstandard) | HIGH | 1.5.7+dfsg-1+deb13u1 |

Les paquets Python de l'image n'ont aucune CVE HIGH ou CRITICAL.

![Résultat Trivy sur l'image](captures/jour3-trivy-image.png)

Désormais, **aucune PR ne peut être fusionnée** tant que ces problèmes ne sont pas corrigés, y
compris les PR de Dependabot. Il reste une limite pour R5 : le CD publie l'image sans attendre ce
workflow. La règle n'est donc respectée que parce que le code est contrôlé avant d'arriver sur
`main`.

### Correction des failles : le test d'abord

Sur la branche `fix/securite`, `tests/test_security.py` a été écrit **avant** toute correction, avec un
test par faille :

| Faille | Test de non-régression | Sur l'ancien code | Correction |
|---|---|---|---|
| Injection SQL (`routes.py:68`) | `?q=' OR '1'='1` ne renvoie aucune tâche | ❌ renvoie les 2 tâches de la base | requête paramétrée : `LIKE ?` |
| Désérialisation YAML (`routes.py:76`) | un document `!!python/object/apply:os.system` est refusé (400) et n'importe rien | ❌ 201, et la commande `echo test-securite` **a été exécutée par le serveur** | `yaml.safe_load`, 400 si le YAML est invalide ou n'est pas une liste |
| Débogueur (`wsgi.py:6`) | `python wsgi.py` ne passe pas `debug=True` | ❌ `debug=True` | option retirée |
| Écoute réseau (`wsgi.py:6`) | `python wsgi.py` n'écoute pas sur toutes les interfaces | ❌ `host='0.0.0.0'` | `127.0.0.1` |

Les tests sur `wsgi.py` exécutent vraiment le fichier, comme `python wsgi.py`, en remplaçant
`Flask.run` pour relever ses arguments : ils vérifient le comportement, pas le texte. Un cinquième
test vérifie qu'une liste YAML de titres est toujours importée.

- **Avant correction :** `4 failed, 1 passed`.
- **Après correction :** `14 passed` (les 9 tests existants et les 5 nouveaux). ruff, Bandit et
  Semgrep ne signalent plus rien.

Deux autres problèmes du TP 3B sont corrigés :

- **`libzstd1` dans l'image :** le `Dockerfile` installe les correctifs de sécurité Debian
  (`apt-get upgrade`) au moment du build. Il n'attend plus que l'image de base officielle soit
  reconstruite.
- **`dependabot-missing-cooldown` :** chaque écosystème attend désormais 7 jours avant de proposer
  une nouvelle version (`cooldown`). Les mises à jour de sécurité ne sont pas retardées. Semgrep
  passe de 3 alertes à 0 sur ce fichier.

### Mise à jour des dépendances

| Paquet | Avant | Après |
|---|---|---|
| Flask | 3.0.3 | 3.1.3 |
| Werkzeug | 3.0.3 | 3.1.9 |
| Jinja2 | 3.1.4 | 3.1.6 |
| requests | 2.31.0 | 2.34.2 |
| pytest (développement) | 8.3.3 | 9.2.0 |

Flask et Werkzeug montent **ensemble** : la PR Dependabot de Flask seule échouait. gunicorn et
PyYAML ne changent pas, car ils n'ont aucune vulnérabilité connue. Le passage de gunicorn de la
version 22 à la 27 est une montée de version majeure : il fera l'objet d'une PR à part, testée en
recette. Dans un environnement neuf, les 14 tests passent, et `pip-audit` répond
« No known vulnerabilities found » pour `requirements.txt` comme pour `requirements-dev.txt`.

### Exception documentée

Après ces corrections, aucune vulnérabilité HIGH ou CRITICAL ne reste sans correctif applicable.
`.trivyignore` contient donc une exception **fictive**, qui montre le format : identifiant,
justification, validation par le RSSI, expiration à 30 jours. L'expiration est écrite
`CVE-… exp:2027-01-02` : Trivy l'applique lui-même. Une fois la date passée, l'exception est ignorée
et le job échoue de nouveau, ce qui rend la limite de 30 jours de R8 automatique.

L'option `ignore-unfixed: true` masque en revanche les vulnérabilités sans aucun correctif, sans
qu'elles apparaissent dans ce fichier. C'est une exception implicite, reprise dans la matrice
ci-dessous.

### Vérification finale

- **PR #36 (`fix/securite`) :** les 9 contrôles passent, dont les 4 obligatoires. Trivy ne signale
  plus `libzstd1` : les correctifs Debian appliqués au build ont suffi. L'historique garde la trace de
  la méthode : le commit des tests (`93eea1b`) précède celui de la correction (`f5feab8`).
- **`main` après la fusion :** les 5 jobs de Security passent (run #34), ainsi que la CI.
- **CD #14 :** il est allé jusqu'en production. Le test de fumée a validé l'application avec
  Flask 3.1.3 dans le conteneur.
- **Dependabot** a fermé de lui-même ses PR devenues inutiles : Flask, requests, Jinja2, pytest et
  l'image Python. Il reste à traiter gunicorn (version majeure), PyYAML et 6 actions.

![CD #14 jusqu'en production après la correction](captures/jour3-cd-production.png)

### Matrice de conformité PSSI

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| **R1** Secrets | gitleaks sur les nouveaux commits à chaque push ou PR, et sur tout l'historique chaque lundi ; hook pre-commit ; protection des pushes par GitHub | job `secrets` de `security.yml` (requis) ; `.pre-commit-config.yaml` ; paramètres du dépôt | résumé du job (« No leaks detected ») ; `.gitleaksignore` daté | Détection par motifs : l'identifiant `AKIA…` n'a été vu par aucun outil. Le hook se contourne (`--no-verify`). La révocation sous 24 h reste une procédure humaine. |
| **R2** Revue et approbation | ruleset : PR obligatoire, approbation d'un Code Owner, liste de contournement vide ; environnement `production` avec relecteur obligatoire, auto-approbation interdite | ruleset `protection-main`, `CODEOWNERS`, job `deploy-production` | historique des PR approuvées ; journal des déploiements, avec le nom de l'approbateur | Un administrateur peut modifier le ruleset lui-même : nous l'avons fait pour la PR #34. La qualité de la revue n'est pas mesurée. |
| **R3** Vulnérabilités corrigeables | pip-audit (toute CVE connue) ; Trivy sur le dépôt et sur l'image (HIGH et CRITICAL avec correctif) ; Dependabot ; exécution chaque lundi | jobs `sca` et `image` (requis) ; `dependabot.yml` | journaux des jobs ; PR Dependabot | Le CD ne dépend pas de `security.yml` : une CVE publiée après la livraison est signalée le lundi suivant, mais la version en production n'est pas retirée. `ignore-unfixed` masque les CVE sans correctif. |
| **R4** Analyse du code | Bandit, bloquant dès la sévérité moyenne ; Semgrep, non bloquant ; tests de non-régression | jobs `bandit` (requis) et `sast` ; `tests/test_security.py` exécuté par la CI | alertes dans Security › Code scanning (SARIF) ; journal Bandit | Semgrep ne bloque pas. Aucun outil n'a vu `debug=True`. Bandit n'analyse que le Python : ni le `Dockerfile`, ni les workflows. |
| **R5** Images | image de base `python:3.12-slim` ; utilisateur non root (UID 10001) ; correctifs Debian appliqués au build ; Trivy sur l'image ; Dependabot `docker` | `Dockerfile` ; job `image` (requis) | résultat Trivy ; `USER 10001` dans le `Dockerfile` | Le CD publie sur GHCR sans attendre le job `image` : l'analyse précède la fusion, pas la publication. L'image de base n'est pas épinglée par digest. Proposition : analyser l'image dans le CD, avant le `push`. |
| **R6** SBOM | SBOM CycloneDX produit par Trivy | job `image` de `security.yml` | artefact `sbom-cyclonedx` | Le SBOM décrit l'image analysée, pas celle que publie le CD, et il est supprimé au bout de 90 jours. Proposition : le produire dans le CD et le joindre à chaque release GitHub. |
| **R7** Moindre privilège, secrets | droits définis job par job (`permissions: {}`) ; `persist-credentials: false` ; actions épinglées par SHA ; secrets d'environnement | tous les workflows ; environnement `production` | droits commentés dans chaque workflow ; zizmor : aucune alerte | **En partie couverte.** zizmor a été lancé à la main, pas dans le pipeline. Les secrets GitHub ne forment pas un coffre dédié : pas de rotation automatique, pas de journal des accès. Proposition : un job zizmor dans `security.yml`, et un coffre (Vault) avec une fédération OIDC. |
| **R8** Dérogations | expiration `exp:` appliquée par Trivy | `.trivyignore`, `.gitleaksignore`, règle IGNORE de `zap-rules.tsv`, exception zizmor de `dast.yml` | fichiers versionnés, avec justification et validation | **En partie couverte.** La validation du RSSI n'est qu'un commentaire. `.gitleaksignore` et les règles IGNORE de ZAP n'ont pas d'expiration. `ignore-unfixed` est une exception implicite. Proposition : déclarer l'équipe sécurité Code Owner des fichiers d'exception. |
| **R9** Tests dynamiques | scan OWASP ZAP *baseline* de l'application démarrée sur le runner, avec des règles FAIL, WARN et IGNORE versionnées ; test de non-régression des en-têtes | `dast.yml`, après chaque CD réussi ; `tests/test_en_tetes.py` dans la CI de chaque PR | tableau des alertes dans le résumé de chaque run ; artefact `rapport-zap` (HTML et JSON, 90 jours) | **En partie couverte.** Le scan a lieu après la mise en production : il ne la bloque pas. Il est passif et ne voit que 4 URL. Proposition : le lancer entre `deploy-recette` et `deploy-production`, et décrire l'API en OpenAPI pour `zap-api-scan.py`. |
| **R10** Conservation 90 jours | rétention des journaux et des artefacts GitHub Actions ; `retention-days: 90` sur le SBOM et le rapport ZAP | paramètres du dépôt ; job `image` de `security.yml`, job `zap` de `dast.yml` | runs, résumés et artefacts ; alertes Code scanning | 90 jours est un plafond sur un dépôt public : rien n'est gardé au-delà, et un administrateur peut supprimer un run. Proposition : exporter les preuves vers un stockage externe immuable. |

### Difficultés rencontrées

- Après l'installation de gitleaks par winget, le terminal de VS Code ne le trouvait pas : il gardait
  l'ancien `PATH`. Il a fallu recharger le `PATH`.
- Le résumé du job gitleaks affiche l'adresse e-mail de l'auteur du commit. Elle est masquée sur la
  capture, car le dépôt est public.
- Nous avons rendu les contrôles obligatoires **avant** de fusionner la PR #34, qui crée le
  workflow. Elle était donc bloquée par ses propres contrôles, qui échouent forcément sur le code
  actuel. Il a fallu retirer les trois contrôles en échec le temps de la fusion, puis les remettre.
  Le bon ordre : publier le workflow sur `main`, puis le rendre obligatoire.
- Les commits des PR #18, #19, #33, #34 et #36 n'ont toujours pas de préfixe Conventional Commits. Seuls
  ceux de Dependabot (`chore(deps): …`) suivent la convention.

## Jour 4 – DAST, non-régression, performance du pipeline

### Performance du pipeline

*Partie d'Antoine.*

#### Mesure avant

Les durées viennent de GitHub Actions (`gh run list`, et `gh api .../jobs` pour le détail des jobs),
sur les exécutions de `main` antérieures aux optimisations. Pour le CD, on additionne la durée des
jobs : la durée totale inclut l'attente de l'approbation de la production, qui peut durer des heures.
Les exécutions annulées ou sautées sont exclues : elles ne mesurent pas le pipeline.

| Workflow | Exécutions mesurées | Médiane avant |
|---|---|---|
| CI | 24, 28, 33, 38, 40 s | **33 s** |
| Sécurité | 34, 40, 42, 43, 51 s ; job Image : 33 à 47 s, dont 9 à 13 s de construction | **42 s** (job Image **36 s**, construction **9 s**) |
| CD | jobs : 50, 55, 56, 62 s (4 déploiements réussis) | **55 s** de jobs, hors attente d'approbation |
| DAST | job : 68, 71, 72, 82, 95 s ; construction : 8 à 21 s | **72 s** (construction **9 s**) |

![Durées des exécutions CI, Sécurité et CD](captures/jour4-ci1.png)

![Durées des exécutions DAST](captures/jour4-ci2.png)

#### Optimisations appliquées

Quatre optimisations (PR #44) :

1. **`timeout-minutes` sur chaque job des cinq workflows** (CI, Sécurité, CD, DAST, Rollback). Le
   défaut de GitHub est de 360 min : on plafonne le pire cas (10 à 30 min selon le job) sans réduire
   la durée normale.
2. **`concurrency` sur `security.yml` et `dast.yml`**, avec
   `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` côté sécurité et sur
   `workflow_dispatch` côté DAST. Une exécution obsolète est annulée au lieu d'occuper un runner ;
   cela ne change pas la durée d'une exécution unique.
3. **Cache Docker `type=gha` en lecture** dans le job « Image (Trivy, SBOM) » de `security.yml` et
   dans `dast.yml` : `docker build` est remplacé par `docker/build-push-action` avec `load: true` et
   `cache-from: type=gha`. Le cache est déjà rempli par le CD sur `main`, ce qui évite de reconstruire
   les couches `apt-get upgrade` et `pip install`.
4. **`paths-ignore: ["**.md", "captures/**"]` sur le `push` de `cd.yml` seulement.** Une fusion de
   documentation ne redéploie plus. Les tags `v*.*.*` ne sont pas filtrés par les filtres de chemin :
   une release déclenche toujours le CD. Aucun `paths-ignore` n'est mis sur `pull_request` en CI ni
   en sécurité, sinon les contrôles obligatoires ne seraient jamais exécutés.

Limite du cache Docker : il conserve une couche `apt-get upgrade` figée, donc l'image peut manquer des
correctifs Debian publiés depuis. Le scan planifié de `security.yml` reconstruit donc l'image **sans
cache** (`no-cache: ${{ github.event_name == 'schedule' }}`) : chaque lundi, Trivy analyse une image
à jour.

#### Mesure après et tableau

Les durées « après » viennent des exécutions qui utilisent les nouveaux workflows : celles de la
PR #44, la fusion `20f60cb` sur `main`, et trois PR Dependabot ouvertes juste après.

| Workflow | Durée avant | Optimisation | Durée après |
|---|---|---|---|
| CI | 33 s | `timeout-minutes` | 27 et 30 s sur `main` et sur la PR #44 : **inchangé**, comme prévu. Le pire cas passe de 360 à 10 ou 15 min. |
| Sécurité | 42 s (job Image 36 s, construction 9 s) | cache Docker `type=gha`, `concurrency`, `timeout-minutes` | job Image **48 s** (médiane de 6 exécutions) : **plus lent**. La construction passe de 9 s à 3 à 8 s, mais l'installation de Buildx ajoute 6 à 14 s. |
| CD | 55 s de jobs | `paths-ignore` docs, `timeout-minutes` | jobs du même ordre (Image 19 et 24 s, recette 10 et 13 s). Le gain est ailleurs : **6 des 20 CD** lancés sur `main` cette semaine (30 %) ne touchaient que la documentation, et ils ne démarrent plus. Chacun attendait une approbation, puis était annulé ou restait en attente. |
| DAST | 72 s (construction 9 s) | cache Docker `type=gha`, `concurrency`, `timeout-minutes` | job **79 s** (DAST #12, après le CD #22) : **plus lent** aussi. Buildx (6 s), la construction (6 s) et son nettoyage (2 s) prennent 14 s, contre 9 s pour `docker build`. Le scan lui-même dure 55 s, et le résultat ne change pas : seules 10063 et 10049 restent. |

**Mesurer a corrigé notre intuition.** Le cache Docker est rentable sur une grosse image, mais la
nôtre se construit en 9 s : préparer Buildx coûte plus que ce que le cache fait gagner. Les vrais
gains viennent des exécutions qu'on évite : les déploiements de documentation (`paths-ignore`) et les
analyses devenues obsolètes (`concurrency`). `timeout-minutes` ne réduit pas la durée normale, il
protège du pire cas. Prochaine étape : retirer le cache des jobs Sécurité et DAST, ce qui supprime en
même temps le risque d'une couche `apt-get upgrade` figée.

### Indicateurs DORA et SLO

*Partie d'Antoine.*

Sortie de `python scripts/dora.py --jours 7` :

```text
=== Indicateurs DORA sur 7 jours ===
Fréquence de déploiement : 12, soit 1.71 par jour
Délai de mise en production : médiane 2.4 min
Taux d'échec des changements : 15 % (1 rollback(s))
Temps de restauration (rollback) : médiane 0.8 min

=== Performance de la CI (70 exécutions) ===
Durée médiane : 0.5 min, p95 : 0.9 min
Taux de succès : 96 %
SLO 95 % des CI < 10 min : respecté
```

![Sortie de dora.py](captures/jour4-DORA.png)

Hypothèses critiquables : un déploiement = CD réussi (les fusions de documentation gonflent la
fréquence) ; délai = commit → fin du CD (revue exclue, attente d'approbation incluse) ; un échec =
CD en échec ou rollback (un blocage en recette n'est pas un incident) ; fenêtre de 7 jours trop courte
pour être significative ; le SLO « 95 % des CI < 10 min » porte sur le pipeline, pas sur le service.

Pour une vraie équipe : événements de déploiement de l'environnement `production`, incidents étiquetés
dans un outil dédié, délai depuis le premier commit de la PR, fenêtre de 30 à 90 jours, et SLO de
disponibilité et de latence de l'API (`/health`).

### IAST

*Partie de Nicolas P.*

`tests/test_iast.py` surveille le « puits » SQL pendant l'exécution des tests fonctionnels :

- **Puits instrumenté :** `routes.get_db` est remplacé par `SondeConnexion`, qui intercepte chaque appel à `execute()`.
- **Marqueur :** `ZZTAINTZZ` est envoyé par trois routes : création (`POST /tasks`), recherche (`GET /tasks/search`) et import YAML (`POST /tasks/import`).
- **Flux :** si le marqueur apparaît **dans le texte SQL**, et non dans les paramètres liés, l'entrée utilisateur a été concaténée dans la requête : c'est une injection possible.

| Code testé | Résultat | Détail |
|---|---|---|
| Code de départ (`445bee7`, dans un `git worktree`) | **1 failed, 2 passed** | Seule la recherche échoue : `SELECT * FROM tasks WHERE title LIKE '%ZZTAINTZZ%'` |
| Code corrigé au jour 3 | **3 passed** | La recherche utilise `LIKE ?` avec `f"%{q}%"` en paramètre lié |

![IAST en échec sur le code de départ](captures/jour4-iast-echec.png)

![IAST au vert sur le code corrigé](captures/jour4-iast-succes.png)

Le fichier passe ruff, et la CI l'exécute avec les autres tests, sans modifier le workflow.

#### Ce que ce test ne peut pas détecter

| Limite | Exemple dans VinciTasks | Outil adapté |
|---|---|---|
| Failles sans flux de données vers le SQL | `yaml.load` du code de départ : le puits est le constructeur YAML, pas `execute()` | SAST |
| Configuration | `debug=True`, écoute sur `0.0.0.0` | SAST, revue |
| Secret écrit en dur | `app/config.py` du code de départ | gitleaks |
| CVE des dépendances | versions vulnérables de Flask ou de Werkzeug | SCA |
| En-têtes manquants | `X-Content-Type-Options`, CSP | DAST |
| Routes non appelées et autres puits | `executescript`, `executemany`, requêtes faites dans `db.py` | couverture, SAST |
| Marqueur transformé | encodé, tronqué, changé de casse ; injection de second ordre | IAST avec suivi de taint |
| Logique et autorisation | pas d'authentification ; tâche accessible par son identifiant (IDOR) | revue, pentest |

Ce test est une **non-régression ciblée** sur l'injection SQL. Il complète le SAST, la SCA et le DAST, mais ne les remplace pas.

### Analyse de cause : PR Dependabot Flask en échec

*Partie de Nicolas P.*

#### Symptôme

- **PR :** #29 `chore(deps): bump flask from 3.0.3 to 3.1.3`, ouverte par Dependabot le 2026-12-02.
- **Workflow :** CI, run `46896297546`. Le job **Lint (ruff)** échoue à l'étape `pip install -r requirements-dev.txt` ; les jobs **Tests** ne s'exécutent pas. Le workflow Sécurité du même commit est vert.
- **Message :**

  ```
  ERROR: Cannot install -r requirements.txt (line 1) and Werkzeug==3.0.3 because these package versions have conflicting dependencies.
  The conflict is caused by:
      The user requested Werkzeug==3.0.3
      flask 3.1.3 depends on werkzeug>=3.1.0
  ERROR: ResolutionImpossible
  ```

![Échec CI de la PR Dependabot Flask](captures/jour4-echec-analyse.png)

Dependabot a fermé la PR (« Looks like flask is up-to-date now ») après le commit `c9c6c64`, qui a mis à jour à la main Flask 3.1.3, Werkzeug 3.1.9 et Jinja2 3.1.6 ensemble.

#### Composant défaillant

**Dépendance**, ou plus précisément la configuration de leur mise à jour (`.github/dependabot.yml`). Le code applicatif n'est pas en cause.

#### Cinq pourquoi

1. **Pourquoi la CI échoue-t-elle ?** pip ne peut pas résoudre les dépendances : Flask 3.1.3 exige Werkzeug ≥ 3.1, alors que `requirements.txt` épingle `Werkzeug==3.0.3`.
2. **Pourquoi Werkzeug n'a-t-il pas été mis à jour en même temps ?** Dependabot ouvre une PR **par paquet** : la PR Flask ne modifie que la ligne `Flask==`.
3. **Pourquoi Dependabot travaille-t-il paquet par paquet ?** C'est son comportement par défaut, et `dependabot.yml` ne définissait aucun `groups:`.
4. **Pourquoi est-ce bloquant ici ?** Les versions sont épinglées exactement (`==`) : les paquets Pallets (Flask, Werkzeug, Jinja2, itsdangerous, click, MarkupSafe) doivent évoluer ensemble.
5. **Pourquoi ne l'a-t-on pas anticipé ?** Au jour 3, Dependabot a été configuré pour le rythme et le `cooldown`, pas pour les liens entre paquets. **Cause principale : la configuration de Dependabot ne tient pas compte des dépendances entre les paquets épinglés.**

#### Correction appliquée et contrôle ajouté

- **Correction :** commit `c9c6c64`, qui met à jour Flask et Werkzeug ensemble. La CI repasse au vert.
- **Contrôle ajouté :** un groupe `pallets` dans `.github/dependabot.yml`. Les paquets liés arrivent désormais dans **une seule PR**, testée en bloc par la CI.
- **Ce qui ne change pas :** la CI reste obligatoire sur les PR Dependabot. Une combinaison incompatible serait encore bloquée avant `main` : l'échec a eu lieu sur la PR, jamais en production.

### DAST avec OWASP ZAP

*Partie de Nicolas Caron.*

La règle R9 impose un test de sécurité dynamique : l'application est analysée pendant qu'elle tourne,
ce qui révèle ce que l'analyse statique ne voit pas, comme les en-têtes HTTP renvoyés par le serveur.
`dast.yml` s'en charge :

| Étape | Ce qu'elle fait |
|---|---|
| Déclenchement | `workflow_run` à la fin du workflow CD ; le job ne tourne que si le CD a réussi. `workflow_dispatch` permet de le lancer à la main, sur n'importe quelle branche. |
| Recette simulée | construit l'image, la démarre sur le runner avec `scripts/deploy.sh` (jour 2), attend `/health` avec `scripts/smoke-test.sh`, puis crée une tâche de test |
| Scan | ZAP *baseline* sur `http://localhost:8000/tasks`. Chaque ligne de `zap-rules.tsv` donne une règle, sa décision (FAIL, WARN ou IGNORE) et un commentaire, séparés par des tabulations. Avec l'option `-I`, seules les règles FAIL font échouer le job. |
| Preuves | tableau des alertes dans le résumé du run ; rapports HTML et JSON archivés 90 jours (artefact `rapport-zap`, R10) |

Choix de mise en œuvre :

- **Moindre privilège (R7) :** `permissions: {}`, puis `contents: read` pour le seul job, et
  `persist-credentials: false`. Le job n'utilise aucun secret.
- **Image ZAP épinglée par digest** (image `stable` du 2026-11-29, ZAP 2.17.1), comme Semgrep au
  jour 3 : elle ne change pas sans une modification relue du workflow.
- **Exception zizmor justifiée (R8).** zizmor classe `workflow_run` parmi les déclencheurs dangereux :
  un tel workflow tourne avec les droits de `main`, et devient une faille s'il exécute le code d'une
  PR externe. Ce n'est pas le cas ici : le CD ne tourne que sur `main` et sur les tags, et le job ne
  lit ni le code ni les artefacts du run qui l'a déclenché. L'exception est justifiée dans le fichier
  (`# zizmor: ignore[dangerous-triggers]`).
- **La condition sur le CD fonctionne :** le run DAST #2 a été sauté (*skipped*), car il suivait le
  CD #15, annulé.

#### Premier scan : échec attendu

Le run DAST #1 (commit `2f446f6`, après le CD #16) **échoue** en 1 min 38 s à l'étape « Scan baseline
OWASP ZAP » : l'en-tête `X-Content-Type-Options` manque sur `/tasks`, et la règle 10021 est en FAIL.
Le résumé et l'archivage du rapport ont tout de même tourné.

![DAST #1 en échec, avec le tableau des alertes](captures/jour4-dast-echec.png)

![Rapport HTML du premier scan](captures/jour4-zap-rapport-avant.png)

#### Décision pour chaque alerte

| Règle | Alerte | Risque | URL concernées | Décision | Justification |
|---|---|---|---|---|---|
| 10021 | X-Content-Type-Options absent | faible | `/tasks` | **FAIL** | Sans `nosniff`, un navigateur peut « deviner » le type d'une réponse et traiter un JSON contenant un titre saisi par l'utilisateur comme du HTML ou du script (XSS). L'application doit ajouter l'en-tête (R9). |
| 10038 | CSP absente | moyen | `/`, `/robots.txt`, `/sitemap.xml` (pages 404 en HTML) | **FAIL** une fois l'en-tête ajouté (WARN dans les règles de départ) | L'API ne charge aucune ressource : `default-src 'none'` ne casse rien. Rendre la règle bloquante après la correction empêche toute régression (R9). |
| 90004 | Cross-Origin-Resource-Policy absent | faible | `/tasks` | **FAIL** une fois l'en-tête ajouté | Sans cet en-tête, un autre site peut charger `/tasks` par une balise `<script>` et tenter d'en lire le contenu par une attaque de type Spectre. `same-origin` n'affecte pas les appels CORS légitimes (R9). |
| 10063 | Permissions-Policy absente | faible | les trois pages 404 | **WARN** | L'API n'utilise aucune fonction du navigateur (caméra, géolocalisation…), et ses seules pages HTML sont des 404 sans script. Le risque restant est faible : il est suivi à chaque scan sans bloquer. |
| 10049 | Contenu stockable et mis en cache | informatif | les 4 URL | **IGNORE** | Simple information. Une fois `Cache-Control: no-store` ajouté, ZAP signale à la place « Non-Storable Content », ce qui est l'état voulu. Dérogation justifiée ici et versionnée dans `zap-rules.tsv` (R8). |

#### Limites

- **Le scan a lieu après la production.** Le CD déploie en production avant que DAST ne démarre : un
  échec du scan ne bloque donc pas la mise en production, alors que R9 demande le test avant.
  Proposition : lancer le scan entre `deploy-recette` et `deploy-production`.
- **La couverture est faible.** Le scan *baseline* est passif et ne suit que les liens, or une API
  JSON n'en expose aucun. ZAP n'a vu que 4 URL : `/tasks` et trois pages qu'il essaie toujours, et qui
  renvoient 404 (75 % des réponses). `/tasks/search`, `/tasks/import` et les requêtes POST ne sont pas
  testés. Proposition : décrire l'API en OpenAPI pour `zap-api-scan.py`, et planifier la nuit un scan
  actif, qui envoie de vraies attaques.

### Correction des en-têtes et non-régression

*Partie de Nicolas Caron.*

**Le test d'abord**, comme au jour 3. `tests/test_en_tetes.py` vérifie les en-têtes sur six réponses :
`/health`, la liste des tâches, une création (201), une création refusée (400), une recherche, et une
page 404 (`/robots.txt`), car ZAP visite des pages d'erreur. Le commit du test seul (`bf34fd4`)
échoue 6 fois ; la correction (`4cd2268`) les fait passer. Une fonction `@app.after_request` de
`app/__init__.py` ajoute les en-têtes à **chaque** réponse, pages d'erreur comprises :

| En-tête | Valeur | Rôle | Alerte ZAP |
|---|---|---|---|
| `X-Content-Type-Options` | `nosniff` | le navigateur ne devine pas le type d'une réponse | 10021 |
| `Content-Security-Policy` | `default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'` | aucune ressource, aucun cadre, aucun formulaire et aucune URL de base autorisés : l'API ne renvoie que du JSON | 10038, 10055 |
| `Cache-Control` | `no-store` | ni le navigateur ni un proxy ne gardent les tâches | 10049 (état voulu) |
| `Cross-Origin-Resource-Policy` | `same-origin` | un autre site ne peut pas charger les réponses en mode *no-cors* | 90004 |

#### Deuxième scan : la correction crée une nouvelle alerte

Lancé à la main sur la branche avant la fusion (DAST #3), le scan est **vert** : 10021, 10038 et 90004
ont disparu, et 10049 devient « Non-Storable Content », avec `no-store` comme preuve.

![DAST #3 vert sur la branche, avec l'alerte 10055](captures/jour4-dast-correction.png)

Une alerte **nouvelle** apparaît pourtant : **10055**, « CSP : directive sans repli » (risque moyen).
Avant la correction, il n'y avait pas de CSP à analyser ; maintenant, ZAP lit son contenu.
`base-uri` ne se replie pas sur `default-src` : l'oublier revient à l'autoriser. L'alerte ne
bloquait pas, faute de règle, mais elle a été corrigée dans la PR #41, avec la même méthode : le test
vérifie les quatre directives (`6b4fde8`, 6 échecs), puis la CSP reçoit `base-uri 'none'`
(`1214979`). Le DAST a donc contrôlé la correction elle-même.

#### Troisième scan et règles finales

Sur la branche de la PR #41 (DAST #6), le scan est **vert** et ne signale plus que les deux alertes
acceptées : 10063 (WARN, 3 pages 404) et 10049 (IGNORE). Sur `main`, le DAST #5 lancé après le CD #18
est également vert.

| Règle | Décision finale | Raison |
|---|---|---|
| 10021, 10038, 10055, 90004 | **FAIL** | défauts corrigés : s'ils reviennent, le scan échoue |
| 10063 | WARN | risque faible accepté (voir les décisions du premier scan) |
| 10049 | IGNORE | état voulu, dérogation justifiée (R8) |

**Deux niveaux de non-régression.** Le test unitaire détecte la disparition d'un en-tête dès la CI de
la PR, en quelques secondes et avant toute fusion. ZAP le confirme sur l'application réellement
démarrée dans son conteneur (gunicorn), ce que le client de test de Flask ne couvre pas.
