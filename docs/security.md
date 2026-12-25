# Security

## Authentication

- Passwords hashed with Argon2.
- JWT access tokens (15 min) plus refresh cookies (HttpOnly, Secure in prod, SameSite strict).
- CSRF token for refresh.

## Authorization

- Organization membership roles: owner, admin, member, viewer.
- Repository-level permissions.

## Multi-tenant isolation

- All queries scoped by organization_id.

## Secrets

- Never commit .env.
- Rotate auth secret key on suspected leak.

## Sandbox

- Code execution should run in isolated containers (not yet enforced for all paths).

## Audit

- Auth events recorded in audit log.
PY
