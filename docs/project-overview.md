# AsyncFlow — Système de traitement de fichiers asynchrone

## 1. Présentation du projet

**AsyncFlow** est une plateforme backend permettant aux utilisateurs d'envoyer des fichiers, de déclencher automatiquement leur traitement en arrière-plan et de récupérer le résultat une fois l'opération terminée.

Le projet met en œuvre une architecture basée sur les **tâches asynchrones**, similaire aux systèmes utilisés par les plateformes modernes de gestion documentaire comme les services de stockage cloud ou les SaaS de traitement de fichiers.

L'objectif principal est de concevoir un système capable de gérer des traitements longs sans bloquer l'API principale.

---

# 2. Fonctionnalités principales

## Gestion des fichiers

- Upload de fichiers via une API REST.
- Stockage sécurisé des fichiers reçus.
- Enregistrement des informations du fichier dans PostgreSQL.
- Consultation du statut de traitement.

Types de fichiers supportés dans la première version :

- Images (`.jpg`, `.png`)
- Fichiers texte (`.txt`)
- Fichiers CSV (`.csv`)

---

## Traitement asynchrone

Après l'upload, un traitement est automatiquement envoyé dans une file d'attente.

Le système permet :

- La création d'un job de traitement.
- L'exécution du traitement par un worker indépendant.
- Le suivi de l'état du job :


pending
processing
done
failed


---

## Résultats de traitement

L'utilisateur peut :

- Consulter l'état d'avancement du traitement.
- Récupérer le résultat généré.
- Consulter les erreurs en cas d'échec.

---

# 3. Technologies utilisées

## Backend API

- Python 3.13
- FastAPI
- Pydantic
- SQLAlchemy

Responsabilités :

- Exposer les endpoints REST.
- Valider les données entrantes.
- Gérer les interactions avec les services internes.

---

## Base de données

- PostgreSQL
- Alembic

Responsabilités :

- Stocker les informations des fichiers.
- Stocker l'historique des traitements.
- Gérer les migrations de schéma.

---

## Traitement asynchrone

- Celery
- Redis

Responsabilités :

- Mettre les tâches en file d'attente.
- Distribuer les traitements aux workers.
- Exécuter les opérations longues indépendamment de l'API.

---

## Infrastructure

- Docker
- Docker Compose

Services conteneurisés :


FastAPI API
|
Celery Worker
|
Redis Queue
|
PostgreSQL Database


---

## Qualité et développement

- uv (gestionnaire Python)
- Ruff (lint + formatage)
- Pytest (tests)
- Git + Conventional Commits

---

# 4. Logique principale du système

Le fonctionnement global suit ce flux :


Utilisateur
|
| Upload fichier
↓
FastAPI API
|
| Sauvegarde fichier
| Création entrée PostgreSQL
|
| Création tâche Celery
↓
Redis Queue
|
↓
Celery Worker
|
| Traitement fichier
|
| Génération résultat
↓
PostgreSQL
|
↓
Utilisateur récupère le résultat


---

# 5. Exemple de traitements réalisés

## Image

Traitement :

- Lecture de l'image.
- Redimensionnement.
- Sauvegarde du résultat.

---

## Fichier texte

Traitement :

- Lecture du contenu.
- Calcul du nombre de mots.
- Génération des statistiques.

---

## CSV

Traitement :

- Analyse des colonnes.
- Calcul de statistiques simples.
- Génération d'un rapport.

---

# 6. Objectifs techniques démontrés

Ce projet doit démontrer la capacité à concevoir un backend moderne avec :

## Architecture backend avancée

- Création d'une API REST professionnelle.
- Séparation claire des responsabilités.
- Organisation scalable du code.

## Systèmes asynchrones

- Compréhension du fonctionnement des queues.
- Gestion de workers indépendants.
- Traitement de tâches longues en arrière-plan.

## Gestion de données

- Modélisation PostgreSQL.
- Utilisation d'un ORM.
- Gestion des migrations.

## Infrastructure moderne

- Conteneurisation Docker.
- Communication entre services.
- Environnement reproductible.

## Qualité logicielle

- Tests automatisés.
- Validation du code.
- Documentation technique.

---

# 7. Évolutions prévues

Ces évolutions ont été réalisées dans les sprints 4 à 8 (voir `sprint.md`) :

- Stockage objet via l'API S3 (SeaweedFS).
- Notifications temps réel via WebSocket.
- Système de retry automatique avec Celery.
- Authentification utilisateur.
- Dashboard de monitoring.
- Pipeline de traitements multi-étapes.

---

# 8. Vision du projet

AsyncFlow a pour objectif de représenter un système backend proche des architectures utilisées dans les applications professionnelles nécessitant :

- traitement de documents,
- génération de rapports,
- analyse automatique de données,
- workflows métier complexes.

Le projet constitue une démonstration pratique des concepts de **backend engineering**, **architecture distribuée légère** et **industrialisation logicielle**.