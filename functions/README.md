# Function App (postes C et D)

Test en local, sans aucun coût Azure :

```bash
npm install -g azurite azure-functions-core-tools@4   # une seule fois
azurite --silent --location .azurite &                 # émulateur de stockage
cd functions
cp local.settings.json.example local.settings.json     # fichier ignoré par Git
python -m venv .venv && source .venv/Scripts/activate   # Git Bash ; macOS/Linux : .venv/bin/activate
pip install -r requirements.txt
func start
```

`local.settings.json` ne doit jamais être commité. En production, les mêmes clés sont des
paramètres d'application de la Function App, et les accès passent par son identité managée.
