"""Prépare le jeu de données : Breast Cancer Wisconsin (Diagnostic), UCI, licence CC BY 4.0.

Usage :  python model/prepare_data.py
Sortie : model/data/breast_cancer.csv (dossier ignoré par Git)
La copie du jeu UCI incluse dans scikit-learn est utilisée : aucun téléchargement nécessaire.
"""
from pathlib import Path

from sklearn.datasets import load_breast_cancer

df = load_breast_cancer(as_frame=True).frame
df.columns = [c.replace(" ", "_") for c in df.columns]
df["diagnostic"] = df.pop("target").map({0: "maligne", 1: "benigne"})

out_dir = Path(__file__).parent / "data"
out_dir.mkdir(exist_ok=True)
df.to_csv(out_dir / "breast_cancer.csv", index=False)
print(df.shape, df["diagnostic"].value_counts().to_dict())
