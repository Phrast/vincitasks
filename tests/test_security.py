"""Tests de non-régression des failles détectées par Bandit et Semgrep (TP 3B).

Chaque test échoue sur l'ancien code et passe sur le code corrigé.
"""
import runpy
from pathlib import Path

import flask
import pytest

from app.config import Config

RACINE = Path(__file__).resolve().parent.parent


# --- Recherche : injection SQL (Bandit B608, Semgrep tainted-sql-string) ---

def test_recherche_injection_sql_ne_renvoie_aucune_tache(client):
    client.post("/tasks", json={"title": "Configurer la CI"})
    client.post("/tasks", json={"title": "Déployer en recette"})
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


# --- Import YAML : désérialisation d'objets Python (Bandit B506, Semgrep avoid-pyyaml-load) ---

def test_import_yaml_refuse_les_objets_python(client):
    charge = '!!python/object/apply:os.system ["echo test-securite"]'
    resp = client.post("/tasks/import", data=charge, content_type="application/x-yaml")
    assert resp.status_code == 400
    assert client.get("/tasks").get_json() == []


def test_import_yaml_accepte_toujours_une_liste_de_titres(client):
    resp = client.post(
        "/tasks/import", data="- Écrire les tests\n- Corriger\n", content_type="application/x-yaml"
    )
    assert resp.status_code == 201
    assert resp.get_json()["imported"] == 2


# --- Serveur de développement (Bandit B104, Semgrep avoid_app_run_with_bad_host, debug=True) ---

@pytest.fixture
def lancement_wsgi(monkeypatch, tmp_path):
    """Exécute wsgi.py comme « python wsgi.py » et renvoie les arguments passés à app.run()."""
    appel = {}
    monkeypatch.setattr(Config, "DATABASE", str(tmp_path / "wsgi.db"))
    monkeypatch.setattr(flask.Flask, "run", lambda self, **kwargs: appel.update(kwargs))
    runpy.run_path(str(RACINE / "wsgi.py"), run_name="__main__")
    assert appel, "wsgi.py doit démarrer le serveur de développement"
    return appel


def test_serveur_de_developpement_sans_debogueur(lancement_wsgi):
    assert lancement_wsgi.get("debug") is not True


def test_serveur_de_developpement_sans_ecoute_sur_toutes_les_interfaces(lancement_wsgi):
    assert lancement_wsgi.get("host") not in ("0.0.0.0", "::", "")
