# Journal de temps (livrable L4)

Une ligne par séance de travail. Chacun ajoute ses lignes ; le poste D fait les totaux en fin de projet.

| Date | Membre | Tâche (code du plan) | Durée (h) | Blocage éventuel |
|---|---|---|---|---|
| 2026-11-28 | joseph | D1 — installation de l'environnement local | 0,5 | |
| 2026-11-28 | joseph | D2 — fonction /api/recent | 0,5 | |
| 2026-11-29 | Arthur | B1 — jeu de données, entraînement et métriques | 1,5 | PC lent (4 Go de RAM) |
| 2026-11-29 | Arthur | B2 — API : modèle chargé, 422 si mauvais nombre de valeurs, test | 1 | |
| 2026-11-29 | joseph | D3 — Création du tableau de bord | 0,5 | |
| 2026-11-29 | joseph | D4 — telemetry.py + requêtes KQL | 0,6 | |
| 2026-11-29 | joseph | D5 — tableau de bord branché sur func-maje | 0,5 | |
| 2026-11-29 | joseph | D6 — publication du tableau de bord dans \$web par deploy.yml | 0,5 | |
| 2026-11-29 | joseph | D6 — rétablit /api/recent (écrasé par la fusion #9), client Cosmos partagé | 0,5 | |
| 2026-11-24 | Hervé | Organisation — répartition des tâches de l'équipe | 0,5 | |
| 2026-11-28 | Hervé | Organisation — squelette du dépôt, protection de main, invitations | 1 | |
| 2026-11-28 | Hervé | A1 — régions autorisées, choix de francecentral | 0,5 | Régions restreintes par Azure for Students |
| 2026-11-28 | Hervé | A2, A4, A5 — socle Azure (infra/deploy.sh), identités et rôles, connexion OIDC | 2 | Git Bash : fins de ligne \r dans les sorties az |
| 2026-11-29 | Hervé | A6, A7 — CI/CD, environnement production, premier déploiement vérifié par /version | 1 | Avertissement Node 20 : actions mises à jour |
| 2026-11-29 | Hervé | A3 — budget de 25 $ avec alertes | 0,5 | |
| 2026-11-29 | Hervé | A2 — configure-apps.sh (paramètres, CORS, télémétrie), accès Azure de Joseph | 0,5 | Paramètres manquants signalés par D ; collage multi-lignes refusé par Git Bash |
| 2026-11-29 | Hervé | A8 — abonnement Event Grid vers le dispatcher | 0,5 | |
| 2026-11-29 | Hervé | A11 — relecture et fusion des PR #1 à #11, approbation des déploiements | 0,5 | |
| 2026-11-29 | joseph | D7 — ajout de captures d'écrans | 0,7 | |
| 2026-11-29 | joseph | D8 — section Observabilité du README, exemples dans docs/exemples/, retrait de test-d6-001.csv | 0,7 | |
| 2026-11-29 | Arthur | B3 — déploiement vérifié sur Azure, exemple curl et capture dans le README | 1 | az CLI absent : URL lue dans le journal GitHub Actions |
| 2026-11-29 | joseph | D9 — liens des captures corrigés, variante KQL 2, nouvelles captures | 0,7 | |
| 2026-11-29 | Mike-Brady | C2 — dispatcher : validation (extension, taille, en-tête CSV du contrat 2), copie dans rejected/ avec motif | 1 | |
| 2026-11-29 | Mike-Brady | C3 — worker : client HTTP partagé, délai d'expiration, /predict, output/, upsert Cosmos idempotent (contrat 5) ; PR #9 | 1,5 | Connexion GitHub impossible depuis Claude : PR ouverte depuis le navigateur |
| 2026-11-29 | Mike-Brady | C5 — appel de record_inference après chaque appel à l'API (succès et échec) | 0,5 | telemetry.py pas encore fusionné : import protégé |
| 2026-11-29 | Mike-Brady | C3 — délai d'expiration de l'API porté à 30 s, EXPECTED_COLUMNS dans configure-apps.sh | 0,5 | Démarrage à froid de l'API proche de 10 s |

## Total par membre
| Membre | Total (h) |
|---|---|
| Hervé | 7 |
| Membre B | |
| Membre C | |
| Membre D | |
