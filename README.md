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

- **Jeu de données** : Breast Cancer Wisconsin (Diagnostic), UCI — licence CC BY 4.0 — 569 lignes, 30 mesures
  numériques. Préparé par `python model/prepare_data.py` (copie incluse dans scikit-learn, rien à télécharger).
- **Tâche** : classification binaire du diagnostic (`maligne` / `benigne`).
- **Modèle** : RandomForest (200 arbres, graine 42), entraîné par
  `python model/train.py --data model/data/breast_cancer.csv --target diagnostic`.
- **Métriques sur le jeu de test (20 %)** — *mesuré* :

| Modèle | F1 macro | AUC |
|---|---|---|
| RandomForest `model-1.0.0.joblib` | **0,9615** | **0,9942** |
| Référence naïve (classe majoritaire) | 0,3871 | 0,5 |

- **Version** : `model-1.0.0.joblib`, copié dans `api/model/` et embarqué dans l'image Docker.

## Déploiement pas à pas

Le socle est créé une seule fois par le propriétaire de l'abonnement d'intégration, puis tout le
code est déployé par GitHub Actions (aucun déploiement manuel du code).

### 1. Socle Azure (une fois, poste A)

```bash
EQ=maje LOC=francecentral GH_REPO=Dknjr/pipeline-ml-azure bash infra/deploy.sh
```

Le script (commenté, relançable sans risque) crée, dans `rg-projet-maje` (étiquettes `projet=dscc`, `equipe=maje`) :

| Ressource | Nom | Rôle |
|---|---|---|
| Cosmos DB (Free Tier) | `cosmos-maje` | base `pipeline`, conteneur `inferences` (clé `/fileName`) |
| Compte de stockage | `stmajepipe` | conteneurs `input`, `output`, `rejected`, `models` ; file `inference-requests` ; site `$web` |
| Log Analytics | `log-maje` | journaux, plafonné à 0,2 Go/jour |
| Application Insights | `appi-maje` | télémétrie de l'API et des fonctions |
| Environnement Container Apps | `cae-maje` | un seul environnement |
| Container App | `api-maje` | API ML, image GHCR publique, 0 à 2 réplicas |
| Function App (Flex Consumption) | `func-maje` (+ plan `ASP-rgprojetmaje-8ff5`) | dispatcher, worker, recent ; identité managée système |
| Identité managée | `id-github-maje` | connexion OIDC de GitHub Actions, Contributor sur le seul groupe |

Rôles de l'identité de `func-maje` : Storage Blob Data Owner, Storage Queue Data Contributor (stockage)
et Cosmos DB Built-in Data Contributor. Aucune clé ni chaîne de connexion dans le code.

Vérification :

```bash
az resource list -g rg-projet-maje --query "[].{nom:name, type:type}" -o table
az identity federated-credential list -g rg-projet-maje --identity-name id-github-maje --query "[].subject" -o tsv
curl -s https://$(az containerapp show -n api-maje -g rg-projet-maje --query properties.configuration.ingress.fqdn -o tsv | tr -d '\r')/version
```

```text
repo:Dknjr/pipeline-ml-azure:environment:production
repo:Dknjr@86850455/pipeline-ml-azure@1475610058:environment:production
{"api_version":"1.0.0","model_version":null}
```

Deux federated credentials sont déclarées : GitHub peut présenter le sujet OIDC au format classique
ou au format avec identifiants numériques (compte et dépôt) ; avec une seule, la connexion échoue
(`AADSTS700213`).

Étapes manuelles : budget de 25 $ avec alertes à 20, 50 et 80 % ; environnement GitHub `production`
avec relecteur obligatoire.

### 2. Déploiement continu (automatique)

1. `ci.yml` (chaque push et pull request) : ruff, pytest ; sur `main`, image publiée sur GHCR
   (`ghcr.io/dknjr/pipeline-ml-azure/api:1.0.0` et `:<sha>`).
2. `deploy.yml` (après une CI verte sur `main`, approbation dans l'environnement `production`) :
   connexion OIDC, mise à jour de `api-maje` avec l'image `:<sha>`, déploiement de `func-maje`,
   puis vérification de `GET /version`.

### 3. Abonnement Event Grid (après le premier déploiement du dispatcher)

```bash
az eventgrid event-subscription create -n blob-to-dispatcher \
  --source-resource-id $(az storage account show -n stmajepipe -g rg-projet-maje --query id -o tsv) \
  --endpoint-type azurefunction \
  --endpoint $(az functionapp show -n func-maje -g rg-projet-maje --query id -o tsv)/functions/dispatcher \
  --included-event-types Microsoft.Storage.BlobCreated \
  --subject-begins-with /blobServices/default/containers/input/
```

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
