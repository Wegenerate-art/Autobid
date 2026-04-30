$ErrorActionPreference = "Stop"
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$CreatedEnvFile = $false
if (-not (Test-Path ".env")) {
    New-Item -ItemType File -Path ".env" | Out-Null
    $CreatedEnvFile = $true
}

try {
    & $Python -m compileall backend/app backend/migrations
    & $Python -m pytest backend/tests
    docker compose -f infrastructure/docker-compose.yml config --quiet

    $env:POSTGRES_PASSWORD = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { "release-check-pass" }
    $env:DATABASE_URL = if ($env:DATABASE_URL) { $env:DATABASE_URL } else { "postgresql://prod_user:prod_pass@postgres:5432/autobid" }
    $env:REDIS_URL = if ($env:REDIS_URL) { $env:REDIS_URL } else { "redis://redis:6379" }
    $env:VITE_API_URL = if ($env:VITE_API_URL) { $env:VITE_API_URL } else { "https://api.customer.autobid.example" }
    $env:VITE_CLERK_PUBLISHABLE_KEY = if ($env:VITE_CLERK_PUBLISHABLE_KEY) { $env:VITE_CLERK_PUBLISHABLE_KEY } else { "pk_test_release" }
    $env:ANTHROPIC_API_KEY = if ($env:ANTHROPIC_API_KEY) { $env:ANTHROPIC_API_KEY } else { "test-key" }
    $env:ANTHROPIC_BASE_URL = if ($env:ANTHROPIC_BASE_URL) { $env:ANTHROPIC_BASE_URL } else { "https://eu.api.anthropic.com" }
    $env:CLERK_SECRET_KEY = if ($env:CLERK_SECRET_KEY) { $env:CLERK_SECRET_KEY } else { "test-clerk" }
    $env:CLERK_JWKS_URL = if ($env:CLERK_JWKS_URL) { $env:CLERK_JWKS_URL } else { "https://clerk.example/.well-known/jwks.json" }
    $env:CLERK_AUTHORIZED_PARTIES = if ($env:CLERK_AUTHORIZED_PARTIES) { $env:CLERK_AUTHORIZED_PARTIES } else { "https://customer.autobid.example" }
    $env:CORS_ORIGINS = if ($env:CORS_ORIGINS) { $env:CORS_ORIGINS } else { "https://customer.autobid.example" }
    $env:DASHBOARD_BASE_URL = if ($env:DASHBOARD_BASE_URL) { $env:DASHBOARD_BASE_URL } else { "https://customer.autobid.example" }
    $env:RESEND_API_KEY = if ($env:RESEND_API_KEY) { $env:RESEND_API_KEY } else { "test-resend" }
    $env:DIGEST_FROM_EMAIL = if ($env:DIGEST_FROM_EMAIL) { $env:DIGEST_FROM_EMAIL } else { "AutoBid <digest@example.com>" }
    $env:DIGEST_TO_EMAIL = if ($env:DIGEST_TO_EMAIL) { $env:DIGEST_TO_EMAIL } else { "ops@example.com" }
    $env:APP_DOMAIN = if ($env:APP_DOMAIN) { $env:APP_DOMAIN } else { "customer.autobid.example" }
    $env:ACME_EMAIL = if ($env:ACME_EMAIL) { $env:ACME_EMAIL } else { "ops@example.com" }

    docker compose -f infrastructure/docker-compose.prod.yml config --quiet
    docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml config --quiet

    Push-Location backend
    try {
        & $Python -m alembic heads
    }
    finally {
        Pop-Location
    }

    Push-Location frontend
    try {
        npm run lint
        npm run build
    }
    finally {
        Pop-Location
    }

    Write-Host "Release checks passed"
}
finally {
    if ($CreatedEnvFile) {
        Remove-Item ".env" -Force
    }
}
