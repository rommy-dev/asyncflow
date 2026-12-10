# Mettre à jour une ancienne installation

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
