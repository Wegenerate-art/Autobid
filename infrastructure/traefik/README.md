# Traefik Deployment

Use `infrastructure/docker-compose.traefik.yml` as an overlay for HTTPS routing:

```sh
docker compose \
  -f infrastructure/docker-compose.prod.yml \
  -f infrastructure/docker-compose.traefik.yml \
  up -d --build
```

Required `.env` values:

- `APP_DOMAIN`, for example `elektro-mueller.autobid.cloud`
- `ACME_EMAIL`

The overlay exposes:

- Dashboard frontend: `https://$APP_DOMAIN`
- Backend API: `https://api.$APP_DOMAIN`
