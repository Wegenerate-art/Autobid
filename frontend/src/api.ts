import { getApiBaseUrl } from "./config";

type AuthTokenProvider = (options?: { skipCache?: boolean }) => Promise<string | null>;

let authTokenProvider: AuthTokenProvider | null = null;

export function setAuthTokenProvider(provider: AuthTokenProvider | null) {
  authTokenProvider = provider;
}

export type Tender = {
  id: string;
  title: string;
  vergabestelle?: string | null;
  status: string;
  match_score: number | null;
  deadline?: string | null;
  created_at?: string | null;
  cpv_code?: string | null;
  cpv_codes?: string[];
  contract_value_eur?: number | string | null;
  location?: string | null;
  region?: string | null;
  language?: string | null;
  required_certifications?: string[];
};

export type TenderDetail = Tender & {
  external_id: string;
  portal_id?: string | null;
  url: string | null;
  parsed_data?: Record<string, unknown>;
};

export type Bid = {
  id: string;
  tender_id: string;
  business_id?: string | null;
  business?: string | null;
  tender_title: string | null;
  tender_external_id?: string | null;
  status: string;
  match_score?: number | null;
  hourly_rate_eur?: number | string | null;
  margin_percent?: number | string | null;
  bid_text?: string | null;
  docx_filename?: string | null;
  download_url?: string | null;
  pdf_download_url?: string | null;
  created_at?: string | null;
  recommendation?: string | null;
  qualification?: Qualification | null;
  override_used?: boolean | null;
  override_reason?: string | null;
};

export type Qualification = {
  eligible?: boolean;
  fit_score?: number;
  confidence?: number;
  recommendation?: string;
  missing_requirements?: string[];
  qualification_gaps?: string[];
  evidence?: string[];
};

export type TenderMatch = {
  id: string;
  tender_id: string;
  tender_title?: string | null;
  tender_status?: string | null;
  business_id?: string | null;
  business?: string | null;
  fit_score: number;
  confidence: number;
  recommendation: "PURSUE" | "CONSIDER" | "SKIP" | string;
  reasoning?: string | null;
  qualification?: Qualification;
  status: string;
  created_at?: string | null;
  updated_at?: string | null;
};

export type CertificationProfile = {
  name: string;
  issuer?: string | null;
  valid_until?: string | null;
  notes?: string | null;
};

export type PastProjectProfile = {
  title: string;
  client?: string | null;
  sector?: string | null;
  region?: string | null;
  cpv_codes: string[];
  value_eur?: number | string | null;
  year?: number | string | null;
  summary?: string | null;
};

export type CpvExpertiseProfile = {
  code: string;
  label?: string | null;
  confidence?: string | null;
  experience_level?: string | null;
  project_count?: number | string | null;
  notes?: string | null;
  verification_status?: string | null;
};

export type TeamCapacityProfile = {
  team_size?: number | string | null;
  available_fte?: number | string | null;
  max_parallel_bids?: number | string | null;
  delivery_capacity_notes?: string | null;
};

export type RequiredLicenseProfile = {
  name: string;
  jurisdiction?: string | null;
  valid_until?: string | null;
  notes?: string | null;
};

export type NoBidRuleProfile = {
  rule_type: string;
  value?: string | null;
  reason?: string | null;
};

export type Business = {
  id: string;
  legacy_customer_id?: string | null;
  name: string;
  branche: string;
  region: string;
  cpv_codes: string[];
  stundensatz_eur?: number | string | null;
  marge_prozent?: number | string | null;
  min_volume_eur?: number | string | null;
  max_volume_eur?: number | string | null;
  tonalitaet?: string | null;
  certifications: CertificationProfile[];
  past_projects: PastProjectProfile[];
  served_regions: string[];
  cpv_expertise: CpvExpertiseProfile[];
  team_capacity: TeamCapacityProfile;
  languages: string[];
  required_licenses: RequiredLicenseProfile[];
  no_bid_rules: NoBidRuleProfile[];
};

export async function apiBaseUrl() {
  return getApiBaseUrl();
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = await getApiBaseUrl();
  const callerHeaders = new Headers(init?.headers);
  const callerProvidedAuth = callerHeaders.has("authorization");
  const buildHeaders = async (skipCache = false) => {
    const headers = new Headers(init?.headers);
    const token = authTokenProvider ? await authTokenProvider({ skipCache }) : null;
    if (!headers.has("content-type")) {
      headers.set("content-type", "application/json");
    }
    if (token && !headers.has("authorization")) {
      headers.set("authorization", `Bearer ${token}`);
    }
    return headers;
  };

  let response = await fetch(`${baseUrl}${path}`, {
    ...init,
    headers: await buildHeaders(false),
  });
  if (response.status === 401 && authTokenProvider && !callerProvidedAuth) {
    response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: await buildHeaders(true),
    });
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = typeof detail === "string"
      ? detail
      : detail?.message || (detail ? JSON.stringify(detail) : `Request failed with status ${response.status}`);
    throw new Error(message);
  }
  return response.json();
}
