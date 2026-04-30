type RuntimeConfig = {
  apiUrl?: string;
  apiBaseUrl?: string;
  defaultApiUrl?: string;
  tenantApiUrls?: Record<string, string>;
};

let apiBaseUrlPromise: Promise<string> | null = null;

function normalizeUrl(url: string) {
  return url.replace(/\/+$/, "");
}

function envApiUrl() {
  return import.meta.env.VITE_API_URL || "http://localhost:8000";
}

export function getApiBaseUrl() {
  if (!apiBaseUrlPromise) {
    apiBaseUrlPromise = fetch("/runtime-config.json", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : {}))
      .then((config: RuntimeConfig) => {
        const hostname = window.location.hostname;
        const tenantUrl = config.tenantApiUrls?.[hostname];
        return normalizeUrl(
          tenantUrl ||
            config.apiUrl ||
            config.apiBaseUrl ||
            config.defaultApiUrl ||
            envApiUrl(),
        );
      })
      .catch(() => normalizeUrl(envApiUrl()));
  }

  return apiBaseUrlPromise;
}
