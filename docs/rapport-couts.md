# Rapport de coûts (livrable L3, poste A)

## Estimation initiale

| Service | Offre | Estimation sur 15 jours |
|---|---|---|
| Functions Flex Consumption | 250 000 exécutions gratuites / mois | 0 $ |
| Container Apps (Consumption) | 0 $ à 0 réplica | 0 $ |
| Event Grid | 100 000 opérations gratuites | 0 $ |
| Stockage (Blob, file, $web) | quelques Mo | < 0,20 $ |
| Cosmos DB Free Tier | 1 000 RU/s et 25 Go gratuits | 0 $ |
| Application Insights / Log Analytics | 5 Go gratuits, plafond 0,2 Go/jour | 0 $ |
| Alerte | quelques centimes | < 0,50 $ |
| **Total** | | **≈ 0 à 1 $** |

## Coût réel à J15

**À COMPLÉTER** — capture de Cost Analysis filtrée sur l'étiquette `projet = dscc`
(`docs/captures/couts.png`). Attention : les coûts arrivent avec 24 à 48 h de décalage.

## Écart expliqué

**À COMPLÉTER**

## Preuve de suppression

**À COMPLÉTER** — captures de `az group exists -n rg-projet-<equipe>` → `false` et de
`az group list -o table` sans groupe `DefaultResourceGroup-*`.
