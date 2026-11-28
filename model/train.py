"""Entraînement reproductible du modèle (poste B).

Usage :  python model/train.py --data model/data/<fichier>.csv --target <colonne_cible>
Sortie : model/model-<VERSION>.joblib + model/metrics.json

À adapter au jeu de données choisi (contrat 1 de docs/contrats.md) : prétraitement,
algorithme et métriques. Gardez une graine fixe, un jeu de test séparé et une référence naïve.
"""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import train_test_split

VERSION = "1.0.0"   # version sémantique : à incrémenter à chaque nouveau modèle
SEED = 42


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True, help="CSV du jeu de données (50 Mo maximum)")
    p.add_argument("--target", required=True, help="nom de la colonne à prédire")
    args = p.parse_args()

    df = pd.read_csv(args.data)
    y = df.pop(args.target)
    X = df.select_dtypes("number")          # TODO poste B : encoder les colonnes non numériques
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=SEED, stratify=y)

    model = RandomForestClassifier(n_estimators=200, random_state=SEED).fit(X_tr, y_tr)
    naive = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)

    def scores(m):
        pred = m.predict(X_te)
        out = {"f1_macro": round(f1_score(y_te, pred, average="macro"), 4)}
        if y.nunique() == 2:
            out["auc"] = round(roc_auc_score(y_te, m.predict_proba(X_te)[:, 1]), 4)
        return out

    metrics = {"version": VERSION, "features": list(X.columns), "model": scores(model), "naive_baseline": scores(naive)}
    out_dir = Path(__file__).parent
    joblib.dump({"model": model, "features": list(X.columns), "version": VERSION}, out_dir / f"model-{VERSION}.joblib")
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
