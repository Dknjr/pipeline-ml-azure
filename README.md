# Pipeline de Machine Learning événementiel sur Azure

Projet de synthèse — Systèmes distribués et IA — ECE Paris 2026-2027.

Un fichier déposé dans `input/` est validé (Event Grid + fonction `dispatcher`), mis en file
(`inference-requests`), traité par la fonction `worker` qui appelle l'API ML sur Container Apps,
puis le résultat est stocké (`output/` + Cosmos DB) et affiché sur le tableau de bord.

> Les sections marquées **À COMPLÉTER** correspondent au livrable L2 de l'énoncé.

## Équipe et organisation

| Poste | Membre | Dossiers | Branche |
|---|---|---|---|
| A — Plateforme Azure, CI/CD, coûts | Hervé | `infra/`, `.github/workflows/`, `docs/` | `poste-a-plateforme` |
| B — Modèle ML et API | Membre B | `model/`, `api/` | `poste-b-modele-api` |
| C — Pipeline événementiel | Membre C | `functions/` (dispatcher, worker) | `poste-c-pipeline` |
| D — Données, tableau de bord, observabilité | Membre D | `functions/` (recent), `web/`, `docs/kql/` | `poste-d-donnees-web` |

### Règles Git

1. Cloner une fois : `git clone https://github.com/<compte>/pipeline-ml-azure.git`
2. Se placer sur sa branche : `git switch poste-x-...`
3. Travailler, puis `git add`, `git commit -m "..."`, `git push`.
4. Ouvrir une **pull request vers `main`**, relue par un autre membre ; fusion seulement si la CI est verte.
5. Récupérer régulièrement le travail des autres : `git switch main && git pull && git switch - && git merge main`.

Jamais de secret dans le dépôt (clé, chaîne de connexion, mot de passe) : pénalité de −2.
Les réglages locaux vont dans `functions/local.settings.json` (ignoré par Git).

## Architecture

**À COMPLÉTER** — schéma dans `docs/architecture.md` (ou image dans `docs/captures/`).

## Choix de la région

**Région retenue : `francecentral` (France Centre).**

L'abonnement Azure for Students n'autorise que quelques régions (stratégie « Allowed resource
deployment regions »), et la Function App exige une région compatible avec le plan Flex Consumption.
Seules les régions présentes dans les deux listes conviennent :

```bash
export MSYS_NO_PATHCONV=1
az policy assignment list --query "[?parameters.listOfAllowedLocations].parameters.listOfAllowedLocations.value[]" -o tsv | tr -d '\r' | sort -u > /tmp/autorisees.txt
az functionapp list-flexconsumption-locations --query "[].name" -o tsv | tr -d '\r' | sort -u > /tmp/flex.txt
comm -12 /tmp/autorisees.txt /tmp/flex.txt
```

```text
austriaeast
belgiumcentral
francecentral
germanywestcentral
```

Raisons du choix :

- **Proximité** : région la plus proche de Paris, donc la latence la plus faible pour l'équipe et la démonstration.
- **Cosmos DB validé en premier** : le compte Cosmos DB Free Tier, service le plus souvent refusé
  sur les abonnements étudiants, a été créé avec succès dans cette région avant tout le reste.
- **Repli prévu** : `austriaeast` (déjà validée lors du lab 5), en cas de refus d'un autre service.

`tr -d '\r'` retire les retours chariot que Azure CLI ajoute sous Windows (Git Bash) ; sans lui,
la comparaison des deux listes échoue.

## Jeu de données et modèle

**À COMPLÉTER (poste B)** — jeu de données (lien, licence), tâche, deux métriques sur le jeu de test
comparées à une référence naïve, version du modèle (`model-1.0.0.joblib`).

## Déploiement pas à pas

**À COMPLÉTER (poste A)** — voir `infra/deploy.sh`, puis la CI/CD (`.github/workflows/`).

## Exemples

**À COMPLÉTER** — appel `curl https://<api>/predict`, événement Event Grid reçu, message de file.

## Observabilité

**À COMPLÉTER (poste D)** — 3 requêtes KQL avec captures, métriques personnalisées, alerte déclenchée.

## Restrictions Azure for Students rencontrées

| Restriction | Message vu | Solution appliquée |
|---|---|---|
| **À COMPLÉTER** | | |

## Livrables

- Rapport de coûts : `docs/rapport-couts.md`
- Journal de temps : `docs/journal-de-temps.md`
- Contrats d'interface : `docs/contrats.md`
