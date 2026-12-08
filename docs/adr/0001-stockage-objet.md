# 0001 — Stockage objet avec SeaweedFS

Date : 2026-11-26
Statut : accepté

## Contexte

L'API et le worker partagent aujourd'hui les fichiers grâce à un dossier commun, monté dans les deux conteneurs par Docker Compose (`.:/app`).
Cela ne fonctionne plus si l'API et les workers tournent sur des machines différentes.

## Options envisagées

- Amazon S3 : écarté car il n'est pas gratuit dans la durée, ce qui convient mal à un projet de portfolio.
- MinIO : écarté car le dépôt de l'édition communautaire est archivé.
- SeaweedFS : retenu car il est open source, tourne en local dans un seul conteneur et expose une API compatible S3, avec les URLs présignées.

## Décision

Utiliser SeaweedFS. Le code ne dépend que de l'API S3, pas de SeaweedFS.

## Conséquences

- Avantage : l'API et les workers n'ont plus besoin d'un disque partagé, et changer de fournisseur S3 devrait se limiter à la configuration.
- Inconvénient : un service de plus à lancer et à configurer.
- Limite : la compatibilité avec Amazon S3 n'a pas été testée.
