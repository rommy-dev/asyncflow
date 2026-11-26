# asyncflow

API de traitement de fichiers en arrière-plan (FastAPI, Celery, Redis, PostgreSQL).

## Lancer le projet

```bash
cp .env.example .env
```

```bash
docker compose up -d --build
```

```bash
docker compose exec api uv run alembic upgrade head
```

L'API est disponible sur http://localhost:8000/docs.

## Utilisation

- `POST /files/upload` : envoie un fichier et lance son traitement.
- `GET /files/{id}/result` : résultat si le traitement est `done`, message d'erreur s'il est `failed`, code 409 tant qu'il n'est pas terminé.
- `GET /jobs/{id}/result` : statut, résultat et erreur à partir de l'identifiant du job, sans 409.
- `GET /health` : 503 si la base de données est indisponible.

Les erreurs d'entrée/sortie temporaires sont réessayées jusqu'à 3 fois, avec un délai croissant. Un fichier absent ou une image illisible échoue immédiatement.

## Tests

```bash
uv run pytest
```

La CI (`.github/workflows/ci.yml`) vérifie le formatage, le lint et les tests à chaque push sur `develop` et sur les pull requests vers cette branche.
