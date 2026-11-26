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
- `GET /files/{id}/result` : statut, résultat ou erreur du traitement.
- `GET /jobs/{id}/result` : même information, à partir de l'identifiant du job.

## Tests

```bash
uv run pytest
```
