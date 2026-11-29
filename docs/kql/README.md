# Requêtes KQL (poste D)

À exécuter dans le portail Azure : **Application Insights `appi-maje` → Journaux (Logs)**.
Les métriques personnalisées viennent de `functions/telemetry.py` (appelé par le worker) ;
les requêtes HTTP de l'API et de la Function App sont collectées automatiquement (OpenTelemetry).

> Les métriques sont envoyées environ toutes les 60 s : attendre 2 à 3 minutes après un dépôt
> de fichier avant de lancer les requêtes. Choisir la plage de temps « 24 dernières heures ».

## 1. Inférences par heure

```kql
customMetrics
| where name == "inferences_total"
| summarize inferences = sum(value) by bin(timestamp, 1h), succes = tostring(customDimensions.success)
| order by timestamp asc
| render columnchart
```

Capture : `docs/captures/kql-1-inferences-par-heure.png`

## 2. Les 5 fichiers les plus lents

```kql
customMetrics
| where name == "model_latency_ms"
| summarize latence_max_ms = max(valueMax),
            latence_moy_ms = round(sum(valueSum) / sum(valueCount), 1)
          by fichier = tostring(customDimensions.fileName)
| top 5 by latence_max_ms desc
```

Capture : `docs/captures/kql-2-fichiers-lents.png`

Variante sans métrique personnalisée (durée totale par fichier, lue dans le journal du worker
« Inférence terminée <id> : <prédiction> (<durée> ms) ») — utile si des métriques ont été perdues :

```kql
traces
| where message startswith "Inférence terminée"
| parse message with "Inférence terminée " doc_id " : " prediction " (" duree_ms:real " ms)"
| extend fichier = tostring(split(doc_id, ":")[0])
| summarize duree_max_ms = max(duree_ms) by fichier, prediction
| top 5 by duree_max_ms desc
```

## 3. Répartition des codes HTTP (API et Function App)

```kql
requests
| summarize appels = count() by service = cloud_RoleName, code = resultCode
| order by service asc, appels desc
| render columnchart kind=stacked
```

Capture : `docs/captures/kql-3-codes-http.png`

## Requête de l'alerte (étape D6)

Latence p95 de `/predict` sur l'API, évaluée toutes les 15 minutes ; l'alerte se déclenche si
le résultat dépasse le seuil (par exemple 1 000 ms, l'inférence devant prendre moins d'une seconde).

```kql
requests
| where name has "/predict"
| summarize p95_ms = percentile(duration, 95), erreurs = countif(success == false), appels = count()
```

Variante sur le taux d'erreur : `| summarize taux_erreur = 100.0 * countif(success == false) / count()`.
