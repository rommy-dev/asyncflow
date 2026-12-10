# AsyncFlow — Récapitulatif des sprints

Ce document suit l'avancement du projet du sprint 1 au sprint 8.

**Dernière mise à jour :** 2026-12-10
**Sprint actif :** aucun, les huit sprints sont terminés

## Vue d'ensemble

| Sprint | Thème                      | Statut    |
| ------ | --------------------------- | --------- |
| 1      | Foundations                 | Terminé  |
| 2      | File Management             | Terminé  |
| 3      | Async Processing            | Terminé  |
| 4      | Fiabilité et finition      | Terminé   |
| 5      | Authentification            | Terminé  |
| 6      | Stockage objet (SeaweedFS, API S3) | Terminé  |
| 7      | Temps réel (WebSocket)     | Terminé  |
| 8      | Monitoring et pipelines     | Terminé  |

Les sprints 1 à 3 sont documentés à partir du travail réalisé. Les sprints 4 à 8 sont une planification issue de la section « Évolutions prévues » de `project-overview.md` et peuvent être ajustés.

---

## Sprint 1 — Foundations

**Statut :** Terminé

**Objectif :** disposer d'une API FastAPI qui démarre et communique avec PostgreSQL.

**Livrables**

- Projet initialisé avec `uv` (version Python dans `.python-version`).
- Application FastAPI (`app/main.py`).
- Configuration centralisée avec `pydantic-settings` (instance unique `settings`) et fichiers `.env` et `.env.example`.
- Connexion PostgreSQL via SQLAlchemy 2.0, avec `pool_pre_ping=True`.
- Alembic configuré, première migration volontairement vide (baseline anchor).
- Endpoint `GET /health`, qui renvoie 503 si la base est indisponible.

**Décisions techniques**

| Décision               | Raison                                                   |
| ----------------------- | -------------------------------------------------------- |
| Migration initiale vide | Point d'ancrage propre dans l'historique                 |
| `pool_pre_ping=True`  | Résilience en production (connexions mortes)            |
| `pydantic-settings`   | Source unique de configuration, facile à mocker en test |

---

## Sprint 2 — File Management

**Statut :** Terminé

**Objectif :** permettre l'upload et la consultation de fichiers.

**Livrables**

- Modèle `File` : clé primaire UUID, enum `FileStatus`, `server_default=func.now()`.
- Schémas Pydantic.
- Couche service : validation des types, noms de fichiers en UUID, écriture par chunks.
- Routes `POST /files/upload` et `GET /files/{id}`.
- Placeholder `GET /files/{id}/result`.
- Migration Alembic, relue manuellement avant application.
- Suite Pytest sur SQLite en mémoire.

**Décisions techniques**

| Décision                                 | Raison                                            |
| ----------------------------------------- | ------------------------------------------------- |
| UUID plutôt qu'auto-incrément           | Pas d'énumération possible des ressources       |
| Noms de fichiers générés en UUID       | Évite les collisions et l'injection de chemins   |
| Écriture par chunks                      | Pas de fichier entier chargé en mémoire         |
| `set` pour les content types autorisés | Recherche en O(1)                                 |
| SQLite en mémoire pour les tests         | Tests indépendants de PostgreSQL                 |
| Relecture des migrations autogénérées  | Alembic peut produire des opérations inattendues |

---

## Sprint 3 — Async Processing

**Statut :** Terminé

**Objectif :** exécuter les traitements en arrière-plan, sans bloquer l'API.

**Livrables**

- Redis ajouté dans Docker Compose.
- Configuration Celery : `task_track_started=True`, `task_acks_late=True`.
- Service worker Celery dédié.
- Tâches de traitement : txt (comptage de mots), csv (statistiques de colonnes), images (redimensionnement).
- Modèle `Job` avec les états `pending`, `processing`, `done`, `failed`.
- Endpoint FastAPI de suivi du statut.
- Logique métier dans `app/services/file_processing_service.py`, wrappers Celery minces dans `app/tasks/`.

**Décisions techniques**

| Décision                                        | Raison                                                                                            |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| Logique dans les services, tâches Celery minces | Testable sans broker, pas de logique dupliquée                                                   |
| Session DB propre au worker                      | Le worker est un processus séparé, il ne peut pas réutiliser la session d'une requête FastAPI |
| `task_track_started=True`                      | Statut fiable pendant l'exécution                                                                |
| `task_acks_late=True`                          | Une tâche n'est acquittée qu'après son exécution, donc pas perdue si le worker plante         |

**Points à vérifier avant de clore définitivement**

- Tests avec `task_always_eager = True`.
- `GET /files/{id}/result` fonctionnel de bout en bout.

---

## Sprint 4 — Fiabilité et finition

**Statut :** Terminé

**Objectif :** rendre le pipeline asynchrone robuste et testé de bout en bout.

**Livrables prévus**

- Retry automatique Celery (`autoretry_for`, backoff exponentiel, `max_retries`).
- Distinction entre erreurs temporaires (retry) et erreurs définitives (`failed`).
- `GET /files/{id}/result` complet : résultat si `done`, erreur si `failed`, 409 si le traitement n'est pas terminé.
- Logs structurés dans les tâches (début, fin, erreur).
- Tests `test_tasks.py` avec `task_always_eager = True`, plus `test_services.py` et `test_api.py` complétés.
- Pipeline CI : `ruff format --check`, `ruff check`, `pytest`.

**Critères de fin**

- [X] Un upload produit un résultat récupérable via l'API.
- [X] Un traitement qui échoue passe en `failed` avec un message d'erreur consultable.
- [X] Les tâches ont des tests automatisés.
- [X] La CI passe sur `develop`.

---

## Sprint 5 — Authentification

**Statut :** Terminé

**Objectif :** associer chaque fichier à un utilisateur et protéger l'API.

**Livrables prévus**

- Modèle `User` et migration.
- `app/core/security.py` : hash des mots de passe, création et vérification de JWT.
- Endpoints d'inscription et de connexion.
- Dépendance FastAPI qui extrait l'utilisateur courant.
- Clé étrangère `user_id` sur `File`, avec contrôle d'accès : un utilisateur ne voit que ses fichiers.
- Tests des accès autorisés et refusés.

**Critères de fin**

- [X] Les routes `/files` exigent un token valide.
- [X] Un utilisateur ne peut pas lire les fichiers d'un autre.

**Décisions techniques**

| Décision                                  | Raison                                                       |
| ------------------------------------------ | ------------------------------------------------------------ |
| Mots de passe hachés avec Argon2          | Empreinte irréversible, lente à attaquer                     |
| JWT signé (HS256) contenant l'id          | Pas de session en base, l'id ne change jamais                |
| 404 pour le fichier d'un autre            | Ne révèle pas que la ressource existe                        |
| `files.user_id` obligatoire               | Aucun fichier sans propriétaire                              |

---

## Sprint 6 — Stockage objet (SeaweedFS, API S3)

**Statut :** Terminé

**Objectif :** remplacer le stockage disque local par un stockage objet partagé entre l'API et les workers.

**Livrables prévus**

- Service SeaweedFS dans Docker Compose (voir [la note de décision](adr/0001-stockage-objet.md)).
- Abstraction de stockage dans `app/services/` (interface commune disque local / S3).
- Migration des chemins de fichiers en base.
- URLs présignées pour le téléchargement des résultats.

**Critères de fin**

- [X] L'API et le worker accèdent au même stockage sans volume partagé.
- [X] Un changement de backend de stockage ne touche pas les routes.

**Décisions techniques**

| Décision                                     | Raison                                                          |
| -------------------------------------------- | --------------------------------------------------------------- |
| Interface `Storage` (disque local ou S3)     | Le reste du code ne connaît pas le backend                      |
| Clés en base plutôt que chemins              | Valables quel que soit le stockage                              |
| Erreurs S3 traduites en erreurs Python       | `OSError` est relancée, `FileNotFoundError` ne l'est pas        |
| Deux adresses S3 (interne et publique)       | L'adresse fait partie de la signature d'une URL présignée       |
| Seul le dossier `app/` est monté dans Docker | Rechargement du code en développement, sans partage de données   |

---

## Sprint 7 — Temps réel (WebSocket)

**Statut :** Terminé

**Objectif :** notifier le client des changements de statut sans polling.

**Livrables prévus**

- Endpoint WebSocket de suivi d'un job.
- Publication des changements d'état via Redis pub/sub depuis le worker.
- Gestion de la déconnexion et de l'authentification sur le WebSocket.
- Tests du flux de notification.

**Critères de fin**

- [X] Un client connecté reçoit les transitions `pending`, `processing`, puis `done` ou `failed`.

**Décisions techniques**

| Décision                                      | Raison                                                      |
| --------------------------------------------- | ----------------------------------------------------------- |
| Suivi par fichier (`/files/{id}/ws`)          | Le client reçoit l'id du fichier à l'envoi, pas celui du job |
| Jeton dans le premier message                 | Un navigateur ne peut pas ajouter d'en-tête, et l'URL est journalisée |
| Abonnement avant la lecture de l'état         | Aucun changement ne se perd entre les deux                  |
| Relecture de la base après 15 s de silence    | Redis pub/sub ne rejoue pas un message perdu                |
| Échec de publication ignoré (avec un log)     | Une notification ne doit pas faire échouer un traitement    |

---

## Sprint 8 — Monitoring et pipelines multi-étapes

**Statut :** Terminé

**Objectif :** observer le système et chaîner plusieurs traitements.

**Livrables prévus**

- Monitoring des workers : Flower, ou Prometheus et Grafana.
- Pipelines multi-étapes avec `chain` et `group` Celery.
- Documentation finale : README, schéma d'architecture, guide de lancement avec `docker compose up`.

**Critères de fin**

- [X] L'état des queues et des workers est visible dans un tableau de bord.
- [X] Un pipeline à plusieurs étapes s'exécute et expose son état.
- [X] La documentation permet de lancer le projet depuis zéro.

**Décisions techniques**

| Décision                              | Raison                                                           |
| ------------------------------------- | ---------------------------------------------------------------- |
| Flower plutôt que Prometheus/Grafana  | Prêt à l'emploi pour Celery, un seul service en plus             |
| Flower limité à `127.0.0.1`           | Le tableau de bord n'a pas de mot de passe                       |
| Table `job_steps`, une ligne par étape | Les étapes parallèles n'écrivent jamais la même ligne           |
| Pipeline réservé aux images           | Texte et CSV n'ont qu'un seul traitement                         |

---

## Checklist commune à chaque sprint

- [ ] `uv run ruff format .` et `uv run ruff check .` sans erreur
- [ ] Tests ajoutés et `uv run pytest` au vert
- [ ] Migration Alembic créée et relue si le modèle change
- [ ] Documentation mise à jour
- [ ] Commits au format Conventional Commits, sur une branche `feature/*` fusionnée dans `develop`
