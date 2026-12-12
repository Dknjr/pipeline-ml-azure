# Pipeline de Machine Learning événementiel sur Azure

Projet de synthèse — Systèmes distribués et IA — ECE Paris 2026-2027.

Un fichier déposé dans `input/` est validé (Event Grid + fonction `dispatcher`), mis en file
(`inference-requests`), traité par la fonction `worker` qui appelle l'API ML sur Container Apps,
puis le résultat est stocké (`output/` + Cosmos DB) et affiché sur le tableau de bord.

## Équipe et organisation

| Poste | Membre | Dossiers | Branche |
|---|---|---|---|
| A — Plateforme Azure, CI/CD, coûts | Hervé | `infra/`, `.github/workflows/`, `docs/` | une branche par tâche (`a8-event-grid`…) |
| B — Modèle ML et API | Arthur | `model/`, `api/` | `poste-b-modele-api` |
| C — Pipeline événementiel | Mike-Brady | `functions/` (dispatcher, worker) | `poste-c-pipeline` |
| D — Données, tableau de bord, observabilité | Joseph | `functions/` (recent), `web/`, `docs/kql/` | `poste-d-donnees-web` |

### Règles Git

1. Cloner une fois : `git clone https://github.com/Dknjr/pipeline-ml-azure.git`
2. Pour chaque tâche, partir de `main` à jour sur une branche courte nommée d'après le code du plan :
   `git switch main && git pull && git switch -c a8-event-grid` (ou travailler sur sa branche de poste,
   en la mettant à jour depuis `main` avant chaque pull request).
3. Travailler, puis `git add`, `git commit -m "A8 : ..."`, `git push -u origin <branche>`.
4. Ouvrir une **pull request vers `main`** (`gh pr create --base main --fill`), relue et approuvée par
   un autre membre ; fusion seulement si la CI (`test`) est verte. La branche `main` est protégée.
5. Après la fusion, revenir sur `main` à jour et supprimer la branche courte.

Jamais de secret dans le dépôt (clé, chaîne de connexion, mot de passe) : pénalité de −2.
Les réglages locaux vont dans `functions/local.settings.json` (ignoré par Git).

## Architecture

```mermaid
flowchart LR
  A[Blob input/] -->|BlobCreated| B[Event Grid]
  B --> C[Function dispatcher]
  C -->|valide| D[(File inference-requests)]
  C -->|invalide| R[Blob rejected/]
  D --> E[Function worker]
  D -.->|5 échecs| P[(File poison)]
  E -->|POST /predict| F[API ML - Container Apps 0 à 2 réplicas]
  E --> G[Blob output/]
  E --> H[(Cosmos DB)]
  H --> I[Function recent /api/recent]
  I --> J[Tableau de bord $web]
```

Transverse : Application Insights (OpenTelemetry), GitHub Actions (CI/CD, OIDC), identités managées,
budget et alertes.

| Étape | Service | Détail |
|---|---|---|
| Dépôt | Blob Storage `stmajepipe/input` | fichier CSV (contrat 2) |
| Événement | Event Grid (topic système du compte) | filtre `BlobCreated` + préfixe `input/` |
| Validation | Function `dispatcher` | extension `.csv`, taille ≤ 1 Mo, en-tête ; sinon copie dans `rejected/` + motif |
| File | Queue `inference-requests` | `maxDequeueCount` = 5, puis `inference-requests-poison` |
| Inférence | Function `worker` → API `api-maje` | idempotent (nom du blob + ETag, upsert), délai d'expiration HTTP |
| Résultats | `output/` + Cosmos DB `pipeline/inferences` | clé de partition `/fileName` |
| Affichage | Function `recent` + site `$web` | 20 dernières inférences, actualisation toutes les 30 s |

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

Étapes manuelles : budget de 25 $ avec alertes à 20, 50 et 80 % (`docs/captures/budget-25usd.png`) ;
environnement GitHub `production` avec relecteur obligatoire.

### 1 bis. Configuration des applications (une fois, poste A)

```bash
EQ=maje bash infra/configure-apps.sh
```

Le script ajoute ce que le socle ne pouvait pas encore connaître :

- paramètres de `func-maje` : `COSMOS_ENDPOINT`, `COSMOS_DATABASE`, `COSMOS_CONTAINER`, `API_URL`,
  `ALLOWED_ORIGIN`, `EXPECTED_COLUMNS` (les 30 colonnes du contrat 2), et CORS limité à l'origine
  du site `$web` ;
- chaîne de connexion Application Insights de l'API (variable d'environnement de `api-maje`) ;
- rôle Storage Blob Data Contributor de `id-github-maje` sur le compte de stockage, pour que le
  déploiement publie `web/` dans `$web`.

Il affiche les trois adresses utiles (Function App, site web, API). Ce ne sont pas des secrets.
Le script peut être relancé sans risque après une modification (il l'a été pour `EXPECTED_COLUMNS`).

### 1 ter. Sondes de l'API (une fois, poste A)

```bash
EQ=maje bash infra/probes.sh
```

Le script vérifie d'abord que `GET /health` répond 200 (sinon une sonde liveness ferait redémarrer
l'API en boucle), puis ajoute au conteneur de `api-maje` une sonde **liveness** (toutes les 30 s)
et une sonde **readiness** (toutes les 10 s) sur `/health`, en conservant l'image, les variables,
les ressources et l'échelle de 0 à 2 réplicas. Les déploiements suivants ne changent que l'image :
les sondes restent en place.

| Sondes en place | API à 0 réplica au repos |
|---|---|
| ![Sondes](docs/captures/a-sondes-health.png) | ![0 réplica](docs/captures/a-api-zero-replica.png) |

### 2. Déploiement continu (automatique)

1. `ci.yml` (chaque push et pull request) : ruff, pytest ; sur `main`, image publiée sur GHCR
   (`ghcr.io/dknjr/pipeline-ml-azure/api:1.0.0` et `:<sha>`).
2. `deploy.yml` (après une CI verte sur `main`, approbation dans l'environnement `production`) :
   connexion OIDC, mise à jour de `api-maje` avec l'image `:<sha>` (`API_VERSION` = SHA court),
   déploiement de `func-maje`, publication de `web/` dans `$web`, puis vérification de `GET /version`.

Preuves : `docs/captures/deploy-vert.png` (déploiement approuvé et vert) et
`docs/captures/version-1ad6fd5.png` (`GET /version` renvoie le SHA du commit déployé).

### 3. Abonnement Event Grid (après le premier déploiement du dispatcher)

```bash
EQ=maje bash infra/eventgrid.sh
```

Le script vérifie d'abord que `dispatcher` est déployée, puis crée l'abonnement `blob-to-dispatcher`
(topic système du compte de stockage, `Microsoft.Storage.BlobCreated`, préfixe
`/blobServices/default/containers/input/`) et affiche son état :

```text
Nom                 Etat       Evenements                     Prefixe
------------------  ---------  -----------------------------  ---------------------------------------
blob-to-dispatcher  Succeeded  Microsoft.Storage.BlobCreated  /blobServices/default/containers/input/
```

## Exemples

### Événement Event Grid reçu par `dispatcher`

Forme de l'événement `BlobCreated` (identifiants abrégés) ; le dispatcher en lit `url`,
`contentLength` et `eTag` :

```json
{
  "topic": "/subscriptions/…/resourceGroups/rg-projet-maje/providers/Microsoft.Storage/storageAccounts/stmajepipe",
  "subject": "/blobServices/default/containers/input/blobs/exemple.csv",
  "eventType": "Microsoft.Storage.BlobCreated",
  "eventTime": "2026-11-29T11:48:57Z",
  "data": {
    "api": "PutBlob",
    "contentType": "text/csv",
    "contentLength": 1024,
    "eTag": "0x8DD…",
    "blobType": "BlockBlob",
    "url": "https://stmajepipe.blob.core.windows.net/input/exemple.csv"
  }
}
```

### Message déposé dans la file `inference-requests` (contrat 4)

```json
{"blobName": "exemple.csv", "etag": "0x8DD…", "size": 1024, "receivedAt": "2026-11-29T11:49:01Z"}
```

Correspondance avec l'événement : `blobName` = fin de `data.url` après `/input/` (décodée),
`etag` = `data.eTag`, `size` = `data.contentLength`, `receivedAt` = heure d'envoi par le dispatcher.
Le runtime encode le message en base64 dans la file (c'est ce qu'attend le déclencheur du worker) ;
`blobName:etag` sert de clé d'idempotence : un message rejoué réécrit le même document.

### Fichier invalide rejeté

Test du 29/11 : `test-invalide.txt` déposé dans `input/` a été copié dans `rejected/`, avec le motif
écrit à côté (`docs/captures/rejet-dispatcher.png`) :

```bash
az storage blob upload --account-name stmajepipe -c input -f test-invalide.txt -n test-invalide.txt --auth-mode key
az storage blob list --account-name stmajepipe -c rejected --auth-mode key --query "[].name" -o tsv
```

```json
{"blobName": "test-invalide.txt", "reason": "extension .txt refusée", "rejectedAt": "2026-11-29T11:49:22Z"}
```

### Échec répété du worker : nouvelles tentatives et file poison (C4)

**Réglage** ([`functions/host.json`](functions/host.json)) : `maxDequeueCount` = 5 et
`visibilityTimeout` = 30 s. Toute exception dans `worker` (API injoignable ou en 503, délai de 30 s
dépassé, blob introuvable, CSV illisible) remet le message dans `inference-requests`, invisible
pendant 30 s. Au 5e échec, le runtime le déplace dans **`inference-requests-poison`** et ne le
traite plus. Rien n'est écrit dans `output/` ni dans Cosmos DB pour ce fichier : le tableau de bord
ne l'affiche pas, et aucun document partiel n'existe.

**Ce qui se passe, tentative par tentative** (test local du 30/11, Azurite + `func start`, `API_URL`
pointé vers un port fermé pour simuler une API en panne, `exemple-benigne.csv` dans `input/`) :

```text
14:04:05  Traitement de test-poison.csv:0x1D6FD3699A111A0 (tentative 1)
14:04:07  métriques : test-poison.csv success=False durée=2046.7 ms
14:04:07  Échec de la tentative 1/5, nouvel essai dans 30 s
14:04:08  Executed 'Functions.worker' (Failed) … httpx.ConnectError: [WinError 10061] …
14:04:38  … (tentative 2)   →  Échec de la tentative 2/5
14:05:12  … (tentative 3)   →  Échec de la tentative 3/5
14:05:46  … (tentative 4)   →  Échec de la tentative 4/5
14:06:20  … (tentative 5)
14:06:22  Échec définitif après 5 tentatives, message déplacé dans inference-requests-poison : {"blobName": "test-poison.csv", …}
14:06:22  Message has reached MaxDequeueCount of 5. Moving message to queue 'inference-requests-poison'.
```

État des files après le test : `inference-requests` vide, `inference-requests-poison` contient le
message d'origine, intact :

```json
{"blobName": "test-poison.csv", "etag": "0x1D6FD3699A111A0", "size": 694, "receivedAt": "2026-11-30T14:04:04Z"}
```

Soit environ 2 min 20 s entre le dépôt et la mise en poison (5 essais espacés de 30 s). Chaque échec
est visible : métrique `inferences_total` avec `success=false`, exception dans App Insights, et
l'échec définitif est journalisé au niveau `ERROR`. Le même scénario s'est produit en production le
29/11 (API sans modèle, `503`) et a déclenché l'alerte `alerte-erreurs-api` (voir Observabilité).

**Preuve dans Azure** (30/11, `stmajepipe`) : [`docs/exemples/test-poison-azure.csv`](docs/exemples/test-poison-azure.csv)
a un en-tête conforme au contrat 2, donc le dispatcher l'accepte, mais sa première valeur vaut `abc` :
la conversion en nombre échoue à chaque tentative du worker. Déposé à 14:55 UTC, il est arrivé dans
`inference-requests-poison` après les 5 essais, sans aucun résultat dans `output/` ni dans Cosmos DB.
La file contient aussi le message `test-d6-001.csv` du 29/11, l'échec réel cité ci-dessus.
Dans la file poison, `DequeueCount` repart à 0 : le message y est réinséré comme neuf.

```bash
az storage message peek --account-name stmajepipe -q inference-requests-poison --num-messages 5 --auth-mode key \
  --query "[].content" -o tsv | tr -d '\r' | while read -r c; do echo "$c" | base64 -d; echo; done
```

![Messages dans la file poison, aucun résultat produit](docs/captures/c-poison-azure.png)

**Diagnostic et rejeu** une fois la cause corrigée (le message est déjà en base64 dans la file, on le
remet tel quel) :

```bash
ST="--account-name stmajepipe --auth-mode key"
az storage message peek $ST -q inference-requests-poison --num-messages 32 -o table
# rejouer un message : le lire, le remettre dans la file principale, le supprimer de la file poison
read -r ID POP CONTENT <<< "$(az storage message get $ST -q inference-requests-poison --visibility-timeout 60 \
  --query "[0].{i:id,p:popReceipt,c:content}" -o tsv | tr -d '\r')"
az storage message put $ST -q inference-requests --content "$CONTENT" -o none
az storage message delete $ST -q inference-requests-poison --id "$ID" --pop-receipt "$POP" -o none
```

Rejeu vérifié en local le 30/11 sur Azurite : le message repris est retraité par le worker comme une
tentative 1 (compteur remis à zéro). `tr -d '\r'` est nécessaire sous Git Bash (fins de ligne de `az`).

Le rejeu est sans risque grâce à l'idempotence (`id` = `blobName:etag`, upsert dans Cosmos DB,
`output/` écrasé). Une erreur permanente (CSV aux valeurs non numériques, par exemple) épuise aussi
les 5 tentatives : il faut alors corriger le fichier et le redéposer dans `input/`, ce qui produit un
nouvel ETag et donc un nouveau message.

### Tests de bout en bout sur Azure (C6)

[`infra/tests-e2e.sh`](infra/tests-e2e.sh) dépose trois fichiers dans `input/` et vérifie le résultat
attendu, avec un bilan PASS / FAIL (code de sortie 1 si un test échoue) :

| Test | Fichier | Résultat attendu et vérifié |
|---|---|---|
| valide | `exemple-benigne.csv` | document dans Cosmos DB (lu via `/api/recent`), prédiction `benigne`, `output/<nom>.json`, rien dans `rejected/` |
| invalide | `exemple-invalide.txt` | copie et `<nom>.reason.json` dans `rejected/` (motif « extension .txt refusée »), aucun message en file, rien en sortie |
| poison | voir ci-dessous | message dans `inference-requests-poison` après au moins 2 min (5 tentatives), rien en sortie ni dans Cosmos DB |

```bash
EQ=maje bash infra/configure-apps.sh     # prérequis : à relancer d'abord (API_URL, EXPECTED_COLUMNS, Cosmos)
EQ=maje bash infra/tests-e2e.sh          # les trois tests, environ 6 à 8 min
EQ=maje bash infra/tests-e2e.sh valide invalide
```

Le cas poison se provoque de deux façons (`POISON_MODE`) :

- `fichier` (défaut) : CSV au bon en-tête mais aux 30 valeurs non numériques. Le dispatcher l'accepte
  (il ne contrôle que l'en-tête), le worker lève `ValueError` à chaque tentative. Aucun réglage Azure
  n'est modifié.
- `api` : fichier valide, mais `API_URL` de `func-maje` pointée vers `https://api-injoignable.invalid`
  le temps du test, puis remise à sa valeur d'origine dès le message arrivé en poison (et aussi en cas
  d'erreur ou de Ctrl+C, par un `trap EXIT`). Pendant ce temps, tout fichier déposé par un autre membre
  échoue aussi. En cas de doute, `EQ=maje bash infra/configure-apps.sh` remet `API_URL` à la bonne valeur.

Les fichiers de test portent un suffixe horaire (`e2e-valide-HHMMSS.csv`…) ; le message poison reste
dans la file pour le diagnostic (rejeu : voir C4 ci-dessus).

### Appel de l'API
Test du 29/11 sur l'API en production (`api-maje`, commit `539e011`), avec la 1re ligne du jeu de données
(diagnostic réel : maligne) :

```bash
API=https://api-maje.icytree-aeb58292.francecentral.azurecontainerapps.io
curl -s $API/version
curl -s -X POST $API/predict -H "Content-Type: application/json" -d '{"features": [17.99,10.38,122.8,1001.0,0.1184,0.2776,0.3001,0.1471,0.2419,0.07871,1.095,0.9053,8.589,153.4,0.006399,0.04904,0.05373,0.01587,0.03003,0.006193,25.38,17.33,184.6,2019.0,0.1622,0.6656,0.7119,0.2654,0.4601,0.1189]}'
curl -s -X POST $API/predict -H "Content-Type: application/json" -d '{"features": [1, 2]}'
```

```json
{"api_version":"539e011","model_version":"1.0.0"}
{"prediction":"maligne","confidence":0.96,"model_version":"1.0.0"}
{"detail":"30 valeurs attendues, 2 reçues"}
```

Une entrée avec un mauvais nombre de valeurs renvoie **422** (et non une erreur 500).

Capture : `docs/captures/predict-azure.png`.
## Observabilité

Application Insights `appi-maje`, basé sur l'espace Log Analytics `log-maje` (plafond 0,2 Go/jour),
reçoit la télémétrie OpenTelemetry de l'API (`azure-monitor-opentelemetry`) et des trois fonctions.

### Métriques personnalisées

Envoyées par le worker via [`functions/telemetry.py`](functions/telemetry.py) (`record_inference`,
appelé après chaque appel à `POST /predict`) ; elles arrivent dans la table `customMetrics`.

| Métrique | Type | Dimensions | Sens |
|---|---|---|---|
| `inferences_total` | compteur | `fileName`, `success` | +1 par appel à l'API (une ligne de CSV = une inférence) ; `success=false` en cas d'échec |
| `model_latency_ms` | histogramme | `fileName` | durée de l'appel à `/predict`, inférences réussies uniquement |

La télémétrie ne casse jamais le worker (exceptions interceptées) et ne fait rien en local sans
`APPLICATIONINSIGHTS_CONNECTION_STRING`.

![Métriques personnalisées](docs/captures/d-metriques-custom.png)

### Requêtes KQL

Texte complet des requêtes : [`docs/kql/README.md`](docs/kql/README.md).

| Requête | Capture |
|---|---|
| 1. Inférences par heure | ![KQL 1](docs/captures/kql-1-inferences-par-heure.png) |
| 2. Les 5 fichiers les plus lents | ![KQL 2](docs/captures/kql-2-fichiers-lents.png) |
| 3. Répartition des codes HTTP par service | ![KQL 3](docs/captures/kql-3-codes-http.png) |

### Alerte

- Groupe d'actions `ag-maje` : notification par e-mail.
- Règle `alerte-erreurs-api` (alerte de journal sur `appi-maje`, évaluée toutes les 15 min sur 15 min) :
  se déclenche dès qu'une requête est en échec (`requests | where success == false`).
- Déclenchée volontairement le 29/11 : fichier déposé alors que l'API n'avait pas encore de modèle
  (`503`), donc 5 échecs du worker puis file `inference-requests-poison`.

| Règle | Alerte déclenchée | E-mail reçu |
|---|---|---|
| ![Règle](docs/captures/d-alerte-regle.png) | ![Déclenchée](docs/captures/d-alerte-declenchee.png) | ![E-mail](docs/captures/d-alerte-email.png) |

### Diagnostic avec KQL : exemple réel

Lors du premier test de bout en bout, le tableau de bord restait vide. Les requêtes suivantes ont
montré que le pipeline était bien relié (dispatcher → worker → API) et que seule l'absence de modèle
bloquait (`HTTPStatusError … 503`) :

```kql
requests | where timestamp > ago(30m) | summarize count() by name, resultCode
exceptions
| where timestamp > ago(2h) and cloud_RoleName == "func-maje"
| project timestamp, innermostType, innermostMessage
```

### Tableau de bord

Page statique `web/` publiée dans `$web` par `deploy.yml` :
https://stmajepipe.z28.web.core.windows.net — lit `GET /api/recent` (20 dernières inférences,
CORS limité à l'origine du site) toutes les 30 s ; un tableau et deux graphiques (prédictions par
classe, durée de traitement).

| Local (`FAKE_DATA=1`) | En ligne | `GET /api/recent` | Document Cosmos DB |
|---|---|---|---|
| ![Local](docs/captures/d-dashboard-local.png) | ![En ligne](docs/captures/d-dashboard-en-ligne.png) | ![curl](docs/captures/d-api-recent-curl.png) | ![Cosmos](docs/captures/d-cosmos-document.png) |

Fichiers de test : [`docs/exemples/`](docs/exemples/) (`exemple-maligne.csv`, `exemple-benigne.csv` :
lignes réelles du jeu de données ; `exemple-invalide.txt` : rejeté par le dispatcher).

## Restrictions Azure for Students rencontrées

| Restriction | Message vu | Solution appliquée |
|---|---|---|
| Régions autorisées limitées par une stratégie d'abonnement | déploiement refusé par la stratégie « Allowed resource deployment regions » | intersection des régions autorisées et des régions Flex Consumption (voir « Choix de la région ») ; `francecentral` |
| Cosmos DB Free Tier souvent refusé selon la région | — (précaution : création réussie du premier coup) | Cosmos DB créé en premier dans `deploy.sh` pour valider la région avant tout le reste |
| Pas de construction d'image dans Azure (`az acr build`) et ACR payant | `az acr build` refusé (vu au lab 5) | image construite par GitHub Actions et publiée sur GHCR (gratuit, dépôt public) |
| Rôle Contributor de GitHub insuffisant pour attribuer des rôles | — (prévu par l'énoncé, évité par conception) | rôles créés une fois par le propriétaire (`deploy.sh`, `configure-apps.sh`) |
| Crédit limité (100 $ pour 12 mois, tous cours confondus) | — | budget de 25 $ avec alertes, API à 0 réplica, plafond Log Analytics 0,2 Go/jour |
| Azure CLI sous Windows (Git Bash) | `\r` en fin de valeur, chemins `/subscriptions/…` convertis | `tr -d '\r'` sur les sorties `-o tsv` et `MSYS_NO_PATHCONV=1` dans les scripts |
| Sujet OIDC présenté avec identifiants numériques | `AADSTS700213` (vu au lab 5) | deux federated credentials (format classique et format numérique) |

## Livrables

- Rapport final (PDF, 4 pages) : [`docs/rapport-final.pdf`](docs/rapport-final.pdf)
- Vidéo de démonstration (3 min 16 s) : [`docs/video/demo-pipeline-ml.mp4`](docs/video/demo-pipeline-ml.mp4)
- Rapport de coûts : `docs/rapport-couts.md`
- Captures : `docs/captures/`
- Journal de temps : `docs/journal-de-temps.md`
- Contrats d'interface : `docs/contrats.md`
