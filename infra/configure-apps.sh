#!/usr/bin/env bash
# Configuration des applications après le socle (poste A), à lancer après infra/deploy.sh :
#   EQ=maje bash infra/configure-apps.sh
# - paramètres de la Function App (Cosmos DB, URL de l'API) et CORS limité au site web ;
# - télémétrie Application Insights de l'API ;
# - rôle permettant à GitHub Actions de publier web/ dans $web.
# Relançable sans risque. Aucune adresse e-mail ni secret dans ce fichier.
set -euo pipefail
export MSYS_NO_PATHCONV=1                       # Git Bash : sinon les --scope /... deviennent des chemins Windows
az() { command az "$@" | tr -d '\r'; }          # Git Bash : az renvoie des fins de ligne \r\n en -o tsv

: "${EQ:?définir EQ (nom d equipe), ex. EQ=maje bash infra/configure-apps.sh}"
RG=rg-projet-$EQ; ST=st${EQ}pipe; COSMOS=cosmos-$EQ; FUNC=func-$EQ; API=api-$EQ; AI=appi-$EQ; ID=id-github-$EQ

echo "== 1. Adresses des applications"
FUNC_HOST=$(az functionapp show -n $FUNC -g $RG --query properties.defaultHostName -o tsv)
ORIGIN=$(az storage account show -n $ST -g $RG --query primaryEndpoints.web -o tsv); ORIGIN=${ORIGIN%/}
API_FQDN=$(az containerapp show -n $API -g $RG --query properties.configuration.ingress.fqdn -o tsv)
COSMOS_ENDPOINT=$(az cosmosdb show -n $COSMOS -g $RG --query documentEndpoint -o tsv)

echo "== 2. Paramètres de la Function App et CORS limité au site"
# Contrat 2 (docs/contrats.md) : les 30 colonnes du CSV, dans l'ordre, vérifiées par le dispatcher
EXPECTED_COLUMNS="mean_radius,mean_texture,mean_perimeter,mean_area,mean_smoothness,mean_compactness,mean_concavity,mean_concave_points,mean_symmetry,mean_fractal_dimension,radius_error,texture_error,perimeter_error,area_error,smoothness_error,compactness_error,concavity_error,concave_points_error,symmetry_error,fractal_dimension_error,worst_radius,worst_texture,worst_perimeter,worst_area,worst_smoothness,worst_compactness,worst_concavity,worst_concave_points,worst_symmetry,worst_fractal_dimension"
az functionapp config appsettings set -n $FUNC -g $RG -o none --settings \
  COSMOS_ENDPOINT=$COSMOS_ENDPOINT COSMOS_DATABASE=pipeline COSMOS_CONTAINER=inferences \
  ALLOWED_ORIGIN=$ORIGIN API_URL=https://$API_FQDN EXPECTED_COLUMNS=$EXPECTED_COLUMNS
az functionapp cors add -n $FUNC -g $RG --allowed-origins $ORIGIN -o none 2>/dev/null || echo "(origine CORS déjà présente)"

echo "== 3. Télémétrie de l'API (Application Insights)"
AI_CONN=$(az monitor app-insights component show --app $AI -g $RG --query connectionString -o tsv)
az containerapp update -n $API -g $RG -o none --set-env-vars "APPLICATIONINSIGHTS_CONNECTION_STRING=$AI_CONN"

echo "== 4. GitHub Actions peut publier web/ dans \$web (Storage Blob Data Contributor)"
az role assignment create --role "Storage Blob Data Contributor" -o none \
  --assignee-object-id "$(az identity show -n $ID -g $RG --query principalId -o tsv)" \
  --assignee-principal-type ServicePrincipal \
  --scope "$(az storage account show -n $ST -g $RG --query id -o tsv)"

cat <<EOF

Configuration terminée. Adresses à transmettre à l'équipe :
  Function App : https://$FUNC_HOST   (tableau de bord : https://$FUNC_HOST/api/recent)
  Site web     : $ORIGIN
  API          : https://$API_FQDN
EOF
