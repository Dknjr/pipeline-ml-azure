"""Tests de l'API (poste B) : succès, entrée invalide (422), corps absent.

Un petit modèle factice est injecté : les tests ne dépendent pas du vrai modèle.
"""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main


class FakeModel:
    classes_ = np.array(["non", "oui"])

    def predict_proba(self, rows):
        return np.array([[0.2, 0.8] for _ in rows])


@pytest.fixture
def client():
    with TestClient(main.app) as c:          # déclenche le démarrage, puis on remplace le modèle
        main.state.update(model=FakeModel(), model_version="test")
        yield c


def test_predict_ok(client):
    r = client.post("/predict", json={"features": [1.0, 2.0, 3.0]})
    assert r.status_code == 200
    assert r.json() == {"prediction": "oui", "confidence": 0.8, "model_version": "test"}


def test_predict_invalid_input(client):
    r = client.post("/predict", json={"features": ["abc"]})
    assert r.status_code == 422


def test_predict_missing_body(client):
    r = client.post("/predict")
    assert r.status_code == 422


def test_health_and_version(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/version").json()["model_version"] == "test"


def test_predict_wrong_feature_count(client):
    model = FakeModel()
    model.n_features_in_ = 3
    main.state["model"] = model
    r = client.post("/predict", json={"features": [1.0, 2.0]})
    assert r.status_code == 422
