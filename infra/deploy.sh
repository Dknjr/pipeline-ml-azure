#!/usr/bin/env bash
# Socle Azure du projet (poste A) — commandes de référence de l'énoncé (section 6), commentées.
# À lancer UNE fois par le propriétaire de l'abonnement d'intégration, dans Git Bash ou Cloud Shell :
#   EQ=<equipe> LOC=<region> GH_REPO=<compte>/<depot> bash infra/deploy.sh
# Chaque étape peut être relancée : les ressources existantes sont conservées par Azure.
set -euo pipefail
export MSYS_NO_PATHCONV=1                       # Git Bash : sinon « --scope / » devient un chemin Windows
az() { command az "$@" | tr -d '\r'; }          # Git Bash : az renvoie des fins de ligne \r\n en -o tsv

: "${EQ:?définir EQ (nom d equipe, minuscules)}" "${LOC:?définir LOC (region autorisee)}" "${GH_REPO:?définir GH_REPO (compte/depot)}"
RG=rg-projet-$EQ; ST=st${EQ}pipe; COSMOS=cosmos-$EQ; ENV=cae-$EQ; FUNC=func-$EQ; ID=id-github-$EQ
LAW=log-$EQ; AI=appi-$EQ; API=api-$EQ
GH_IMAGE="ghcr.io/$(echo "$GH_REPO" | tr '[:upper:]' '[:lower:]')/api:1.0.0"

echo "== 0. Fournisseurs de ressources (une fois par abonnement)"
for p in Microsoft.Web Microsoft.App Microsoft.EventGrid Microsoft.DocumentDB \
         Microsoft.OperationalInsights Microsoft.Insights Microsoft.ManagedIdentity; do
  az provider register --namespace $p -o none; done

echo "== 1. Groupe de ressources (étiquettes obligatoires pour le rapport de coûts)"
az group create -n $RG -l $LOC --tags projet=dscc equipe=$EQ -o none

echo "== 2. Cosmos DB Free Tier EN PREMIER (service le plus souvent refusé : valide la région tôt)"
az cosmosdb create -n $COSMOS -g $RG --enable-free-tier true \
  --locations regionName=$LOC failoverPriority=0 isZoneRedundant=False -o none
az cosmosdb sql database create -a $COSMOS -g $RG -n pipeline --throughput 400 -o none
az cosmosdb sql container create -a $COSMOS -g $RG -d pipeline -n inferences --partition-key-path /fileName -o none

echo "== 3. Stockage : conteneurs, file d'attente, site web statique"
az storage account create -n $ST -g $RG -l $LOC --sku Standard_LRS --kind StorageV2 \
  --min-tls-version TLS1_2 --allow-blob-public-access false -o none
for c in input output rejected models; do az storage container create --account-name $ST -n $c -o none; done
az storage queue create --account-name $ST -n inference-requests -o none
az storage blob service-properties update --account-name $ST --static-website --index-document index.html -o none

echo "== 4. Supervision D'ABORD : Log Analytics plafonné à 0,2 Go/jour + Application Insights"
az monitor log-analytics workspace create -g $RG -n $LAW -l $LOC --quota 0.2 -o none
LAW_ID=$(az monitor log-analytics workspace show -g $RG -n $LAW --query id -o tsv)
az monitor app-insights component create --app $AI -g $RG -l $LOC --workspace "$LAW_ID" -o none

echo "== 5. Container Apps : UN environnement, API à 0 réplica au repos"
az containerapp env create -n $ENV -g $RG -l $LOC \
  --logs-workspace-id "$(az monitor log-analytics workspace show -g $RG -n $LAW --query customerId -o tsv)" \
  --logs-workspace-key "$(az monitor log-analytics workspace get-shared-keys -g $RG -n $LAW --query primarySharedKey -o tsv)" -o none
az containerapp create -n $API -g $RG --environment $ENV --image "$GH_IMAGE" --target-port 8000 --ingress external \
  --cpu 0.25 --memory 0.5Gi --min-replicas 0 --max-replicas 2 -o none

echo "== 6. Function App Flex Consumption (Python 3.12, 512 Mo)"
az functionapp create -n $FUNC -g $RG --storage-account $ST --app-insights $AI \
  --flexconsumption-location $LOC --runtime python --runtime-version 3.12 --instance-memory 512 -o none

echo "== 7. Identité de la Function App et ses rôles (le rôle Contributor de GitHub ne peut pas les créer)"
az functionapp identity assign -n $FUNC -g $RG -o none
PID=$(az functionapp identity show -n $FUNC -g $RG --query principalId -o tsv)
ST_ID=$(az storage account show -n $ST -g $RG --query id -o tsv)
for r in "Storage Blob Data Owner" "Storage Queue Data Contributor"; do
  az role assignment create --role "$r" --assignee-object-id $PID --assignee-principal-type ServicePrincipal --scope "$ST_ID" -o none; done
az cosmosdb sql role assignment create -a $COSMOS -g $RG --scope / \
  --principal-id $PID --role-definition-id 00000000-0000-0000-0000-000000000002 -o none

echo "== 8. Identité GitHub (OIDC) : Contributor sur le seul groupe de ressources"
az identity create -n $ID -g $RG -o none
az identity federated-credential create -n github-production --identity-name $ID -g $RG \
  --issuer https://token.actions.githubusercontent.com \
  --subject "repo:${GH_REPO}:environment:production" --audiences api://AzureADTokenExchange -o none
# GitHub peut présenter un sujet avec identifiants numériques (repo:compte@id/depot@id:...) :
# on accepte aussi ce format, sinon la connexion échoue avec AADSTS700213 (vécu au lab 5).
SUBJ_IDS=$(gh api "repos/$GH_REPO" --jq '"repo:\(.owner.login)@\(.owner.id)/\(.name)@\(.id):environment:production"' 2>/dev/null || true)
[ -n "$SUBJ_IDS" ] && az identity federated-credential create -n github-production-ids --identity-name $ID -g $RG \
  --issuer https://token.actions.githubusercontent.com --subject "$SUBJ_IDS" --audiences api://AzureADTokenExchange -o none
az role assignment create --role Contributor \
  --assignee-object-id "$(az identity show -n $ID -g $RG --query principalId -o tsv)" \
  --assignee-principal-type ServicePrincipal --scope "$(az group show -n $RG --query id -o tsv)" -o none

echo "== 9. Secrets (identifiants non sensibles) et variables du dépôt GitHub"
gh secret set AZURE_CLIENT_ID -R "$GH_REPO" --body "$(az identity show -n $ID -g $RG --query clientId -o tsv)"
gh secret set AZURE_TENANT_ID -R "$GH_REPO" --body "$(az account show --query tenantId -o tsv)"
gh secret set AZURE_SUBSCRIPTION_ID -R "$GH_REPO" --body "$(az account show --query id -o tsv)"
gh variable set RESOURCE_GROUP -R "$GH_REPO" --body "$RG"
gh variable set CONTAINERAPP_NAME -R "$GH_REPO" --body "$API"
gh variable set FUNCTIONAPP_NAME -R "$GH_REPO" --body "$FUNC"

cat <<EOF

Socle créé dans $RG ($LOC). Étapes manuelles restantes :
  - Budget de 25 \$ avec alertes à 20, 50 et 80 % (portail > Gestion des coûts > Budgets).
  - Environnement GitHub « production » avec un relecteur obligatoire (Settings > Environments).
  - Après le premier déploiement du code Functions : abonnement Event Grid (voir ci-dessous).

az eventgrid event-subscription create -n blob-to-dispatcher \\
  --source-resource-id $ST_ID --endpoint-type azurefunction \\
  --endpoint \$(az functionapp show -n $FUNC -g $RG --query id -o tsv)/functions/dispatcher \\
  --included-event-types Microsoft.Storage.BlobCreated \\
  --subject-begins-with /blobServices/default/containers/input/
EOF
