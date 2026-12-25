# Deployment Guide

## Docker Compose

```bash
cp .env.example .env
# set strong secrets in .env
docker compose up --build -d
```

## Production checklist

- Set REPOMIND_ENVIRONMENT=production.
- Set a strong REPOMIND_AUTH_SECRET_KEY (>=32 chars).
- Set real database and Redis URLs.
- Enable REPOMIND_LOG_JSON=true.
- Run migrations: alembic upgrade head.
- Configure backups of postgres_data.
- Set CORS origins to production domains.

## Rollback

- Revert to previous image tag.
- Run alembic downgrade if needed.
- Restore database from backup.
PY
