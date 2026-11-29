#!/usr/bin/env bash
# A8 (poste A) : abonnement Event Grid du compte de stockage vers la fonction dispatcher.
# À lancer après un déploiement vert du code Functions :  EQ=maje bash infra/eventgrid.sh
# Filtre exigé par l'énoncé (4.3) : BlobCreated + préfixe /blobServices/default/containers/input/.
set -euo pipefail
export MSYS_NO_PATHCONV=1                       # Git Bash : sinon les /subscriptions/... deviennent des chemins Windows
az() { command az "$@" | tr -d '\r'; }          # Git Bash : az renvoie des fins de ligne \r\n en -o tsv

: "${EQ:?définir EQ (nom d equipe), ex. EQ=maje bash infra/eventgrid.sh}"
RG=rg-projet-$EQ; ST=st${EQ}pipe; FUNC=func-$EQ

echo "== 1. La fonction dispatcher est-elle déployée ?"
FUNCS=$(az functionapp function list -n $FUNC -g $RG --query "[].name" -o tsv)
echo "$FUNCS"
echo "$FUNCS" | grep -q "dispatcher" || { echo "dispatcher absent : attendre un déploiement vert puis relancer."; exit 1; }

echo "== 2. Abonnement Event Grid (topic système du compte de stockage)"
ST_ID=$(az storage account show -n $ST -g $RG --query id -o tsv)
FUNC_ID=$(az functionapp show -n $FUNC -g $RG --query id -o tsv)
az eventgrid event-subscription create -n blob-to-dispatcher \
  --source-resource-id "$ST_ID" --endpoint-type azurefunction \
  --endpoint "$FUNC_ID/functions/dispatcher" \
  --included-event-types Microsoft.Storage.BlobCreated \
  --subject-begins-with /blobServices/default/containers/input/ -o none

echo "== 3. Vérification"
az eventgrid event-subscription show -n blob-to-dispatcher --source-resource-id "$ST_ID" \
  --query "{nom:name, etat:provisioningState, evenements:filter.includedEventTypes[0], prefixe:filter.subjectBeginsWith}" -o table
