# AutoBid Frontend

Vite + React single-page dashboard for AutoBid.

## Local Development

Create the repo-root `.env` from `.env.example`, then set:

```env
VITE_API_URL=http://localhost:8000
VITE_CLERK_PUBLISHABLE_KEY=
```

Run the frontend:

```sh
npm install
npm run dev
```

Open `http://localhost:3000`.

## Runtime API Selection

The app first tries to load `/runtime-config.json`, then falls back to `VITE_API_URL`.

This allows one built frontend artifact to be reused across customer deployments. A deployment can provide a small runtime config file like:

```json
{
  "defaultApiUrl": "https://api.default.example",
  "tenantApiUrls": {
    "customer-a.autobid.example": "https://api.customer-a.example",
    "customer-b.autobid.example": "https://api.customer-b.example"
  }
}
```

Use `public/runtime-config.example.json` as the template.

## Checks

```sh
npm run lint
npm run build
```
