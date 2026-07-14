# AsyncFlow — Development Guidelines

## 1. Objectif

Ce document définit les règles principales à respecter pendant le développement d'AsyncFlow afin de garantir un code propre, maintenable et professionnel.

---

# 2. Gestion du projet Python

## Environnement

Le projet utilise **uv** pour gérer :

- la version Python ;
- l'environnement virtuel ;
- les dépendances.

Commandes principales :

```bash
uv sync
uv add package-name
uv add --dev package-name
```

La version Python du projet est définie dans :

.python-version

# 3. Organisation du code

Le projet suit une architecture séparée par responsabilités :

```text
app
├── api
├── core
├── db
├── main.py
├── models
├── schemas
├── services
├── tasks
├── utils
└── workers
```

## Règle principale

Les routes API doivent rester simples.

La logique métier appartient aux services.

---

# 4. Gestion de la configuration

Les informations sensibles doivent être stockées dans des variables d'environnement.

Exemples :

```text
.env
.env.example
```

⚠️ Le fichier `.env` ne doit jamais être envoyé sur GitHub.

---

# 5. Base de données PostgreSQL

## Règles

- Utiliser **SQLAlchemy** pour communiquer avec PostgreSQL.
- Utiliser **Alembic** pour les migrations.
- Ne jamais modifier la base manuellement en production.

## Workflow

```text
Modification modèle
        ↓
Migration Alembic
        ↓
Application migration
```

---

# 6. API FastAPI

Les endpoints doivent respecter les conventions REST.

## Exemples

```http
POST /files/upload

GET /files/{id}

GET /files/{id}/result
```

Les réponses doivent toujours être cohérentes et les erreurs correctement gérées.

---

# 7. Traitements asynchrones

Les traitements longs ne doivent jamais bloquer l'API.

## Architecture

```text
FastAPI
   ↓
Redis Queue
   ↓
Celery Worker
   ↓
Processing
```

Chaque tâche Celery doit :

- gérer les erreurs ;
- mettre à jour son statut ;
- produire des logs.

---

# 8. Qualité du code

Avant chaque commit :

## Formatage

```bash
uv run ruff format .
```

## Vérification

```bash
uv run ruff check .
```

Le code doit respecter :

- le typage Python ;
- des fonctions simples ;
- des noms explicites.

---

# 9. Tests

Chaque fonctionnalité importante doit avoir des tests.

## Structure

```text
tests/

├── test_api.py
├── test_services.py
└── test_tasks.py
```

## Exécution des tests

```bash
uv run pytest
```

---

# 10. Gestion Git

## Organisation des branches

```text
main
 └── develop
      └── feature/*
```

Les commits utilisent **Conventional Commits**.

## Exemples

```text
feat(upload): add file upload endpoint

fix(worker): handle processing error

docs(readme): update documentation
```

---

# 11. Docker

Les services doivent être isolés :

```text
fastapi
postgres
redis
celery-worker
```

Le projet doit pouvoir être lancé avec :

```bash
docker compose up
```

---

# 12. Checklist avant livraison

Avant de terminer une fonctionnalité :

- [ ] Code formaté et vérifié
- [ ] Tests ajoutés
- [ ] Documentation mise à jour
- [ ] Migration créée si nécessaire
- [ ] Commit propre

---

# Conclusion

Ces règles permettent de maintenir **AsyncFlow** comme un projet backend professionnel, évolutif et facilement maintenable.