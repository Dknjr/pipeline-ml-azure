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

## Coût réel

Relevé dans Cost Analysis le 2 décembre 2026, sur tout le compte Azure for Students, pour novembre :
**0,51 € au total, dont 0,12 € en France Central**, la seule région du projet. Les 0,39 € restants
sont en Austria East : ce sont les ressources du lab 5 (machines virtuelles, Container Registry,
réseau virtuel), sans lien avec ce projet.

![Cost Analysis, novembre 2026](captures/couts.png)

Le relevé n'a pas pu être fait à J15 : les ressources devaient être supprimées dans les 48 h suivant la
soutenance du 2 décembre, soit avant le 15e jour. Les quelques heures de décembre avant la suppression
ajoutent au plus quelques centimes.

## Écart expliqué

L'estimation initiale était de 0 à 1 $ ; le coût réel du projet est d'environ 0,12 €, dans la fourchette
et très loin de l'enveloppe de 25 $. Les postes payants sont ceux prévus : le stockage (Blob, files,
site `$web`) et quelques secondes d'exécution de Container Apps lors des appels à l'API. Tout le reste
est resté dans les offres gratuites : Functions Flex Consumption, Event Grid, Cosmos DB Free Tier,
Application Insights sous le plafond de 0,2 Go/jour, et l'API à 0 réplica au repos.

Une difficulté : l'étiquette `projet=dscc` n'était posée que sur le groupe de ressources, pas sur les
ressources elles-mêmes. Le filtre par étiquette de Cost Analysis ne retrouvait donc pas tout. Nous avons
étiqueté les ressources le 30 novembre et lu le coût par région, la seule du projet étant France Central.

## Preuve de suppression

Le groupe `rg-projet-maje` a été supprimé le 4 décembre 2026, dans les 48 h suivant la soutenance :

```text
$ az group exists -n rg-projet-maje
false

$ az group list -o table
Name              Location     Status
----------------  -----------  ---------
NetworkWatcherRG  austriaeast  Succeeded
```

![Preuve de suppression](captures/suppression.png)

Aucun groupe `DefaultResourceGroup-*` ne reste. `NetworkWatcherRG` est créé automatiquement par Azure
pour la surveillance réseau en Austria East, région du lab 5 ; il n'appartient pas au projet et ne coûte rien.
