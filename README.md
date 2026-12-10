# AsyncFlow

[![CI](https://github.com/rommy-dev/asyncflow/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/rommy-dev/asyncflow/actions/workflows/ci.yml)

**API de traitement de fichiers en arrière-plan.** L'envoi répond sans attendre, des workers traitent le fichier, et le client suit l'avancement en temps réel.

Un traitement long ne doit pas bloquer une requête HTTP. AsyncFlow montre comment construire cette chaîne de bout en bout : file de tâches, reprise sur erreur, stockage objet, notifications et supervision.

![Tâches du pipeline suivies dans Flower](docs/images/flower-tasks.png)

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Stack technique](#stack-technique)
- [Architecture](#architecture)
- [Choix techniques](#choix-techniques)
- [Démarrage rapide](#démarrage-rapide)
- [Utilisation](#utilisation)
- [Captures d'écran](#captures-décran)
- [Tests et qualité](#tests-et-qualité)
- [Limites connues](#limites-connues)

## Fonctionnalités

- **Traitement asynchrone** : statistiques sur les textes et les CSV, redimensionnement et miniature pour les images JPEG et PNG.
- **Pipeline à plusieurs étapes** avec état consultable étape par étape.
- **Suivi en temps réel** par WebSocket authentifié.
- **Reprise sur erreur** : les erreurs temporaires sont réessayées avec un délai croissant, les erreurs définitives échouent tout de suite.
- **Stockage interchangeable** : disque local ou API S3, avec téléchargement par URL présignée.
- **Authentification** par jeton JWT, mots de passe hachés avec Argon2, chaque utilisateur ne voit que ses fichiers.
- **Supervision** des workers, des tâches et de la file d'attente avec Flower.

## Stack technique

| Domaine | Outils |
| --- | --- |
| API | Python 3.13, FastAPI, Pydantic |
| Tâches de fond | Celery, Redis |
| Données | PostgreSQL, SQLAlchemy 2, Alembic |
| Fichiers | SeaweedFS (API S3), boto3, Pillow |
| Exploitation | Docker Compose, Flower |
| Qualité | pytest, Ruff, GitHub Actions, uv |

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

### Cycle d'un fichier

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant S as Stockage S3
    participant R as Redis
    participant W as Worker

    C->>A: POST /files/upload
    A->>S: enregistre le fichier
    A->>R: met la tâche en file
    A-->>C: 201, identifiant du fichier
    C->>A: WebSocket /files/{id}/ws
    R->>W: distribue la tâche
    W->>S: lit le fichier, écrit le résultat
    W->>R: publie le nouvel état
    R-->>A: pub/sub
    A-->>C: processing, puis done
```

### Pipeline d'une image

```mermaid
flowchart LR
    inspect --> resize --> finalize
    inspect --> thumbnail --> finalize
```

`resize` et `thumbnail` s'exécutent en parallèle (`group` Celery), le tout enchaîné avec `chain`. Si une étape échoue, le job passe en `failed` et les étapes suivantes ne démarrent pas.

## Choix techniques

| Choix | Raison |
| --- | --- |
| Interface `Storage` avec deux implémentations | Les routes et les tâches ignorent où sont les fichiers |
| API et worker sans volume de données partagé | Ils pourraient tourner sur des machines différentes |
| Deux adresses S3, interne et publique | L'adresse fait partie de la signature d'une URL présignée |
| Abonnement Redis avant la lecture de l'état | Aucun changement ne se perd entre les deux |
| Relecture de la base après 15 s de silence | Redis pub/sub ne rejoue pas un message perdu |
| Jeton envoyé dans le premier message WebSocket | Il ne finit pas dans les logs avec l'URL |
| Une ligne par étape dans `job_steps` | Les étapes parallèles ne s'écrasent pas |
| 404 pour le fichier d'un autre utilisateur | La réponse ne révèle pas que le fichier existe |

Le choix du stockage est détaillé dans la [note de décision](docs/adr/0001-stockage-objet.md), et la progression du projet dans le [récapitulatif des sprints](docs/sprint.md).

## Démarrage rapide

Prérequis : Git, Docker avec Docker Compose, et les ports 8000, 5432, 6379, 8333 et 5555 libres.

```bash
git clone https://github.com/rommy-dev/asyncflow.git
```

```bash
cd asyncflow
```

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
| Tableau de bord Flower | http://localhost:5555 |
| Stockage S3 | http://localhost:8333 |

Pour une installation plus ancienne, voir le [guide de mise à jour](docs/mise-a-jour.md).

## Utilisation

Créer un compte puis obtenir un jeton :

```bash
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' -d '{"email":"demo@example.com","password":"motdepasse"}'
```

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -d 'username=demo@example.com&password=motdepasse' | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

Envoyer une image (remplacez `photo.png` par la vôtre), noter son `id`, puis le mettre à la place de `ID` :

```bash
curl -X POST localhost:8000/files/upload -H "Authorization: Bearer $TOKEN" -F 'file=@photo.png;type=image/png'
```

```bash
curl localhost:8000/files/ID/steps -H "Authorization: Bearer $TOKEN"
```

```bash
curl -L "localhost:8000/files/ID/result/download?variant=thumbnail" -H "Authorization: Bearer $TOKEN" -o miniature.png
```

### Routes

| Route | Rôle |
| --- | --- |
| `POST /auth/register` | Crée un compte (`email`, `password` de 8 caractères minimum), 409 si l'email est pris |
| `POST /auth/login` | Formulaire `username` (l'email) et `password`, renvoie un jeton valable 30 minutes |
| `GET /auth/me` | Utilisateur connecté |
| `POST /files/upload` | Envoie un fichier et lance son traitement |
| `GET /files/`, `GET /files/{id}` | Liste et détail de vos fichiers |
| `GET /files/{id}/result` | Résultat, ou message d'erreur, 409 tant que le traitement n'est pas terminé |
| `GET /files/{id}/steps` | État de chaque étape du pipeline (liste vide pour un texte ou un CSV) |
| `GET /files/{id}/result/download` | Image produite, `?variant=thumbnail` pour la miniature |
| `WS /files/{id}/ws` | Suivi en temps réel |
| `GET /jobs/{id}/result` | Statut et résultat à partir de l'identifiant du job |
| `GET /health` | 503 si la base de données est indisponible |

Les routes `/files` et `/jobs` exigent l'en-tête `Authorization: Bearer <jeton>`. Sur `/docs`, utilisez le bouton **Authorize**. Avec le stockage S3, le téléchargement répond par une redirection 307 vers une URL présignée valable 5 minutes.

### Suivi en temps réel

Après la connexion à `ws://localhost:8000/files/{id}/ws`, envoyez `{"token": "<jeton>"}` dans les 10 secondes. Le serveur envoie l'état actuel puis chaque changement, par exemple :

```json
{"status": "pending", "result": null, "error": null}
{"status": "processing", "result": null, "error": null}
{"status": "done", "result": {"word_count": 3, "char_count": 13}, "error": null}
```

Il ferme la connexion après `done` ou `failed` (code 1000). Code 1008 : jeton refusé ou fichier introuvable. Code 1011 : Redis indisponible.

## Captures d'écran

### Documentation interactive de l'API

![Documentation OpenAPI d'AsyncFlow](docs/images/api-docs.png)

### Supervision des workers

![Tableau de bord Flower des workers](docs/images/flower-workers.png)

## Tests et qualité

73 tests couvrent l'API, l'authentification et le contrôle d'accès, les tâches et leurs reprises, le stockage, le pipeline et le WebSocket. Ils n'ont besoin ni de Docker, ni de Redis, ni de SeaweedFS, seulement de [uv](https://docs.astral.sh/uv/) et d'un fichier `.env`.

```bash
uv run pytest
```

```bash
uv run ruff check .
```

La CI GitHub Actions vérifie le formatage, le lint et les tests à chaque push sur `develop` et sur les pull requests vers cette branche.

## Limites connues

Cette configuration Docker Compose est faite pour le développement local, pas pour la production.

- L'API tourne avec rechargement automatique, et PostgreSQL et Redis publient leurs ports sans chiffrement.
- Flower n'a pas de mot de passe : il n'écoute que sur `127.0.0.1`.
- La compatibilité avec Amazon S3 n'a pas été testée.
- Si le stockage est arrêté, un envoi répond par une erreur 500 au lieu d'un message explicite.
- Les jetons expirent après 30 minutes, sans renouvellement.

## Structure du projet

```
app/
  api/        routes HTTP et WebSocket
  core/       configuration, sécurité, Celery
  db/         session et migrations Alembic
  models/     tables SQLAlchemy
  services/   logique métier (stockage, jobs, notifications)
  tasks/      tâches Celery et pipeline
tests/        suite pytest
docs/         décisions, suivi des sprints, captures
```
