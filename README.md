# asyncflow

API de traitement de fichiers en arrière-plan : l'envoi répond tout de suite, un worker traite le fichier, le client suit l'avancement en temps réel.

FastAPI, Celery, Redis, PostgreSQL, SeaweedFS (API S3), Flower.

- Texte : nombre de mots et de caractères.
- CSV : nombre de lignes et colonnes.
- Image JPEG ou PNG : pipeline à plusieurs étapes qui produit une image redimensionnée et une miniature.

## Architecture

```mermaid
flowchart LR
    client([Client])
    api[API FastAPI]
    worker[Worker Celery]
    redis[(Redis)]
    db[(PostgreSQL)]
    s3[(SeaweedFS)]
    flower[Flower]

    client -- HTTP et WebSocket --> api
    client -- URL présignée --> s3
    api -- tâches --> redis
    redis -- tâches --> worker
    worker -- changements d'état --> redis
    redis -- pub/sub --> api
    api --> db
    worker --> db
    api -- envoi --> s3
    worker -- lecture et écriture --> s3
    flower -- surveillance --> redis
```

### Pipeline d'une image

```mermaid
flowchart LR
    inspect --> resize --> finalize
    inspect --> thumbnail --> finalize
```

`resize` et `thumbnail` s'exécutent en parallèle (`group` Celery), le tout enchaîné avec `chain`. Si une étape échoue, le job passe en `failed` et les étapes suivantes ne démarrent pas.

## Lancer le projet depuis zéro

Prérequis : Git, Docker avec Docker Compose, et les ports 8000, 5432, 6379, 8333 et 5555 libres. [uv](https://docs.astral.sh/uv/) n'est nécessaire que pour lancer les tests.

Après avoir cloné le dépôt, dans son dossier :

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

| Service | Adresse |
| --- | --- |
| Documentation interactive de l'API | http://localhost:8000/docs |
| Tableau de bord Flower (workers, tâches, file d'attente) | http://localhost:5555 |
| Stockage S3 | http://localhost:8333 |

Flower n'a pas de mot de passe : il n'est accessible que depuis votre machine.

## Premier essai

Créer un compte puis obtenir un jeton :

```bash
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' -d '{"email":"demo@example.com","password":"motdepasse"}'
```

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -d 'username=demo@example.com&password=motdepasse' | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

Envoyer une image (remplacez `photo.png` par la vôtre) et noter son `id` :

```bash
curl -X POST localhost:8000/files/upload -H "Authorization: Bearer $TOKEN" -F 'file=@photo.png;type=image/png'
```

```bash
curl localhost:8000/files/ID/steps -H "Authorization: Bearer $TOKEN"
```

```bash
curl -L "localhost:8000/files/ID/result/download?variant=thumbnail" -H "Authorization: Bearer $TOKEN" -o miniature.png
```

## Routes

- `POST /auth/register` : crée un compte à partir d'un JSON `email` et `password` (8 caractères minimum). Code 409 si l'email est déjà pris.
- `POST /auth/login` : reçoit un formulaire `username` (l'email) et `password`, et renvoie un jeton valable 30 minutes.
- `GET /auth/me` : renvoie l'utilisateur connecté.
- `POST /files/upload` : envoie un fichier et lance son traitement.
- `GET /files/` et `GET /files/{id}` : liste et détail de vos fichiers.
- `GET /files/{id}/result` : résultat si le traitement est `done`, message d'erreur s'il est `failed`, code 409 tant qu'il n'est pas terminé.
- `GET /files/{id}/steps` : état de chaque étape d'un pipeline. Liste vide pour un texte ou un CSV.
- `GET /files/{id}/result/download` : télécharge l'image produite (`?variant=thumbnail` pour la miniature). Avec le stockage S3, répond par une redirection 307 vers une URL présignée valable 5 minutes.
- `WS /files/{id}/ws` : suivi en temps réel.
- `GET /jobs/{id}/result` : statut, résultat et erreur à partir de l'identifiant du job, sans 409.
- `GET /health` : 503 si la base de données est indisponible.

Les routes `/files` et `/jobs` exigent l'en-tête `Authorization: Bearer <jeton>`, sinon elles répondent 401. Chaque utilisateur ne voit que ses fichiers et leurs jobs : ceux des autres répondent 404. Sur `/docs`, utilisez le bouton **Authorize**.

Les erreurs d'entrée/sortie temporaires sont réessayées jusqu'à 3 fois, avec un délai croissant. Un fichier absent ou une image illisible échoue immédiatement.

## Suivi en temps réel

`ws://localhost:8000/files/{id}/ws` envoie l'état du traitement à chaque changement, sans que le client ait à redemander.

1. Après la connexion, envoyez `{"token": "<jeton>"}` dans les 10 secondes. Le jeton ne passe pas dans l'URL pour ne pas finir dans les logs.
2. Le serveur envoie l'état actuel, puis les suivants : `{"status": ..., "result": ..., "error": ...}`.
3. Il ferme la connexion après `done` ou `failed` (code 1000). Code 1008 : jeton refusé ou fichier introuvable. Code 1011 : Redis indisponible.

## Stockage des fichiers

Avec Docker Compose, l'API et le worker enregistrent les fichiers dans SeaweedFS et ne partagent aucun dossier de données. Les clés `S3_ACCESS_KEY` et `S3_SECRET_KEY` du fichier `.env` protègent ce stockage. La compatibilité avec Amazon S3 n'a pas été testée.

Hors Docker Compose, `STORAGE_BACKEND=local` (valeur par défaut) écrit sur le disque.

## Mettre à jour une ancienne installation

Après un `git pull`, reconstruisez et migrez :

```bash
docker compose up -d --build -V
```

```bash
docker compose exec api uv run alembic upgrade head
```

Si vous avez des fichiers dans `uploads/` ou `results/`, copiez-les une fois vers SeaweedFS (rien n'est supprimé) :

```bash
STORAGE_BACKEND=s3 S3_ENDPOINT_URL=http://localhost:8333 uv run python -m scripts.copy_local_files_to_s3
```

Si votre base contient des fichiers envoyés avant l'ajout de l'authentification, la migration échoue car ils n'ont pas de propriétaire. En développement, supprimez-les avant `alembic upgrade head` (suppression définitive, résultats compris) :

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DELETE FROM files"'
```

## Tests

```bash
uv run pytest
```

Les tests n'ont besoin ni de Docker, ni de Redis, ni de SeaweedFS, mais d'un fichier `.env`. La CI (`.github/workflows/ci.yml`) vérifie le formatage, le lint et les tests à chaque push sur `develop` et sur les pull requests vers cette branche.
