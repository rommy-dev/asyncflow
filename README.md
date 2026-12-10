# asyncflow

API de traitement de fichiers en arrière-plan (FastAPI, Celery, Redis, PostgreSQL).

## Lancer le projet

```bash
cp .env.example .env
```

Dans `.env`, remplacez la valeur de `JWT_SECRET_KEY` (clé qui signe les jetons) par le résultat de cette commande :

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

```bash
docker compose up -d --build
```

```bash
docker compose exec api uv run alembic upgrade head
```

L'API est disponible sur http://localhost:8000/docs.

Si votre base contient des fichiers envoyés avant l'ajout de l'authentification, la migration échoue car ils n'ont pas de propriétaire. En développement, supprimez-les avant `alembic upgrade head` (suppression définitive, résultats compris) :

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DELETE FROM files"'
```

## Stockage des fichiers

Avec Docker Compose, l'API et le worker enregistrent les fichiers dans SeaweedFS (API S3) et ne partagent aucun dossier de données. Les clés `S3_ACCESS_KEY` et `S3_SECRET_KEY` du fichier `.env` protègent ce stockage.

Hors Docker Compose, `STORAGE_BACKEND=local` (valeur par défaut) écrit sur le disque.

Si vous avez des fichiers dans `uploads/` ou `results/` d'une ancienne version, copiez-les une fois vers SeaweedFS (rien n'est supprimé) :

```bash
STORAGE_BACKEND=s3 S3_ENDPOINT_URL=http://localhost:8333 uv run python -m scripts.copy_local_files_to_s3
```

## Suivi en temps réel

`ws://localhost:8000/files/{id}/ws` envoie l'état du traitement à chaque changement, sans que le client ait à redemander.

1. Après la connexion, envoyez `{"token": "<jeton>"}` dans les 10 secondes. Le jeton ne passe pas dans l'URL pour ne pas finir dans les logs.
2. Le serveur envoie l'état actuel, puis les suivants : `{"status": ..., "result": ..., "error": ...}`.
3. Il ferme la connexion après `done` ou `failed` (code 1000). Code 1008 : jeton refusé ou fichier introuvable. Code 1011 : Redis indisponible.

## Authentification

- `POST /auth/register` : crée un compte à partir d'un JSON `email` et `password` (8 caractères minimum). Code 409 si l'email est déjà pris.
- `POST /auth/login` : reçoit un formulaire `username` (l'email) et `password`, et renvoie un jeton valable 30 minutes.
- `GET /auth/me` : renvoie l'utilisateur connecté.

Les routes `/files` et `/jobs` exigent l'en-tête `Authorization: Bearer <jeton>`, sinon elles répondent 401. Chaque utilisateur ne voit que ses fichiers et leurs jobs : ceux des autres répondent 404. Sur `/docs`, utilisez le bouton **Authorize**.

## Utilisation

- `POST /files/upload` : envoie un fichier et lance son traitement.
- `GET /files/{id}/result` : résultat si le traitement est `done`, message d'erreur s'il est `failed`, code 409 tant qu'il n'est pas terminé.
- `GET /files/{id}/result/download` : télécharge l'image produite. Avec le stockage S3, répond par une redirection 307 vers une URL présignée valable 5 minutes.
- `GET /jobs/{id}/result` : statut, résultat et erreur à partir de l'identifiant du job, sans 409.
- `GET /health` : 503 si la base de données est indisponible.

Les erreurs d'entrée/sortie temporaires sont réessayées jusqu'à 3 fois, avec un délai croissant. Un fichier absent ou une image illisible échoue immédiatement.

## Tests

```bash
uv run pytest
```

La CI (`.github/workflows/ci.yml`) vérifie le formatage, le lint et les tests à chaque push sur `develop` et sur les pull requests vers cette branche.
