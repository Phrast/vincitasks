# Rapport de TP – CI/CD M1

Nom(s) : Nicolas (trinôme)
Dépôt : https://github.com/Phrast/vinvitasks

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

`CODEOWNERS` et le modèle de PR ont été ajoutés par la PR #1. Les trois membres sont Code Owners de
`.github/workflows/` : si le propriétaire du dépôt l'était seul, ses propres PR sur la CI seraient
bloquées, car GitHub interdit à l'auteur d'une PR de l'approuver.

### Preuve du refus de push direct

Le push direct sur `main` est refusé (`GH013` : *Changes must be made through a pull request*).

![Push direct sur main refusé](captures/jour1-push-refuse.png)

### PR « priorite » (PR #2)

Nouveau champ `priorite` (`basse`, `normale`, `haute` ; `normale` par défaut). Une valeur invalide
est refusée avec un code 400. Trois tests ont été ajoutés, et les 9 tests passent.

### Difficultés rencontrées

Les commits des PR #1 et #2 ne respectent pas le format Conventional Commits. Comme `main` est
protégée contre le push forcé, cet historique ne peut plus être corrigé. Nous vérifions désormais le
format des commits avant d'ouvrir une PR.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
