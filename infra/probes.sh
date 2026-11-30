#!/usr/bin/env bash
# Poste A : sondes liveness et readiness de l'API sur GET /health (énoncé, section 4.2).
# À lancer une fois, après un déploiement où /health répond 200 :  EQ=maje bash infra/probes.sh
# Les déploiements suivants (az containerapp update --image) conservent les sondes.
set -euo pipefail
export MSYS_NO_PATHCONV=1                       # Git Bash : chemins /subscriptions/... non convertis
az() { command az "$@" | tr -d '\r'; }          # Git Bash : fins de ligne \r\n en -o tsv

: "${EQ:?définir EQ (nom d equipe), ex. EQ=maje bash infra/probes.sh}"
RG=rg-projet-$EQ; API=api-$EQ

echo "== 1. /health répond-il 200 ? (sinon la sonde liveness ferait redémarrer l'API en boucle)"
FQDN=$(az containerapp show -n $API -g $RG --query properties.configuration.ingress.fqdn -o tsv)
echo "API : https://$FQDN"
CODE=000
for essai in 1 2 3; do                          # l'API peut être à 0 réplica : le premier appel la réveille
  CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "https://$FQDN/health" || true)
  echo "essai $essai : GET /health -> $CODE"
  [ "$CODE" = 200 ] && break
  sleep 10
done
[ "$CODE" = 200 ] || { echo "/health ne répond pas 200 : sondes non ajoutées."; exit 1; }

echo "== 2. Ajout des sondes au conteneur (image, variables, ressources et échelle conservées)"
# Le YAML accepte le JSON : on reprend la configuration actuelle et on ajoute seulement les sondes.
NAME=$(az containerapp show -n $API -g $RG --query "properties.template.containers[0].name" -o tsv)
IMAGE=$(az containerapp show -n $API -g $RG --query "properties.template.containers[0].image" -o tsv)
ENV_JSON=$(az containerapp show -n $API -g $RG --query "properties.template.containers[0].env" -o json | tr -d "\n")
RES_JSON=$(az containerapp show -n $API -g $RG --query "properties.template.containers[0].resources" -o json | tr -d "\n")
SCALE_JSON=$(az containerapp show -n $API -g $RG --query "properties.template.scale" -o json | tr -d "\n")
PORT=$(az containerapp show -n $API -g $RG --query properties.configuration.ingress.targetPort -o tsv)

cat > probes.tmp.yaml <<YAML
properties:
  template:
    containers:
      - name: $NAME
        image: $IMAGE
        env: $ENV_JSON
        resources: $RES_JSON
        probes:
          - type: Liveness
            httpGet: { path: /health, port: $PORT }
            initialDelaySeconds: 10
            periodSeconds: 30
            failureThreshold: 3
          - type: Readiness
            httpGet: { path: /health, port: $PORT }
            initialDelaySeconds: 5
            periodSeconds: 10
            failureThreshold: 3
    scale: $SCALE_JSON
YAML
az containerapp update -n $API -g $RG --yaml probes.tmp.yaml -o none
rm -f probes.tmp.yaml

echo "== 3. Vérification"
az containerapp show -n $API -g $RG \
  --query "{sondes:properties.template.containers[0].probes[].type, chemin:properties.template.containers[0].probes[0].httpGet.path, minReplicas:properties.template.scale.minReplicas, maxReplicas:properties.template.scale.maxReplicas}" -o yamlc
echo "GET /health -> $(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "https://$FQDN/health" || true)"
