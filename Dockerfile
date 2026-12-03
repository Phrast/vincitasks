# syntax=docker/dockerfile:1

# ---------- Étape build : installe les dépendances dans /install ----------
FROM python:3.12-slim AS build

WORKDIR /build
# requirements.txt est copié seul et avant le code : la couche des dépendances
# reste en cache tant que ce fichier ne change pas.
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- Image finale : ne reçoit que le résultat du build ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VINCITASKS_DB=/tmp/vincitasks.db

# Correctifs de sécurité Debian publiés depuis la construction de l'image de base (R3, R5),
# par exemple libzstd1 (CVE-2026-124851) signalé par Trivy
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non root dédié (UID 10001), sans shell ni répertoire personnel
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin vincitasks

COPY --from=build /install /usr/local

WORKDIR /app
# Le code appartient à root : l'application ne peut pas le modifier
COPY app/ app/
COPY wsgi.py .

# Placée en fin de fichier : changer de version ne reconstruit pas les couches précédentes
ARG APP_VERSION=0.0.0-dev
ENV APP_VERSION=${APP_VERSION}

USER 10001

EXPOSE 8000

# L'image slim n'a pas curl : le test de santé utilise Python
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"]

CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
