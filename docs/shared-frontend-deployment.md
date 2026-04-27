# Shared Frontend Deployment

## Recommendation

Use one centrally deployed Vite frontend for all customers, and keep customer-specific backends, databases, Redis instances, workers, and secrets isolated per customer VPS.

This removes the need to run a frontend container on every customer VPS. UI updates ship once, while each customer still keeps data and operational secrets on their own backend host.

## Request Flow

```text
customer-a.autobid.example
  -> shared static frontend
  -> runtime config maps hostname to https://api.customer-a.example
  -> customer A backend VPS
  -> customer A Postgres / Redis / workers
```

## Runtime Configuration

Vite environment variables are build-time values, so a truly shared frontend needs runtime configuration. The frontend now attempts to load `/runtime-config.json` before falling back to `VITE_API_URL`.

Example:

```json
{
  "defaultApiUrl": "https://api.default.example",
  "tenantApiUrls": {
    "customer-a.autobid.example": "https://api.customer-a.example",
    "customer-b.autobid.example": "https://api.customer-b.example"
  }
}
```

## Backend Requirements

- Each customer backend should set `CORS_ORIGINS` to the shared frontend origin.
- Each customer backend keeps its own `DATABASE_URL`, `REDIS_URL`, `ANTHROPIC_API_KEY`, and worker schedule.
- The frontend should only receive public values, such as `VITE_CLERK_PUBLISHABLE_KEY`.
- Private values such as `ANTHROPIC_API_KEY`, `DATABASE_URL`, `REDIS_URL`, and `CLERK_SECRET_KEY` should never be required by the browser app.

## Container Strategy

Local development can keep the `frontend` service in Docker Compose.

For production customer VPS deployments, omit the frontend service and run only:

- `postgres`
- `redis`
- `backend`
- `celery_worker`
- `celery_beat`
- optional `uptime-kuma`

The shared frontend can be hosted on static hosting, a CDN, or one small central Nginx/Caddy container.
