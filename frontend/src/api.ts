import { getApiBaseUrl } from "./config";

export type Tender = {
  id: string;
  title: string;
  vergabestelle?: string | null;
  status: string;
  match_score: number | null;
  deadline?: string | null;
  created_at?: string | null;
};

export type TenderDetail = Tender & {
  external_id: string;
  cpv_code?: string | null;
  url: string | null;
};

export type Bid = {
  id: string;
  tender_id: string;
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
};

export type Customer = {
  id: string;
  name: string;
  branche: string;
  region: string;
  cpv_codes: string[];
  stundensatz_eur?: number | string | null;
  marge_prozent?: number | string | null;
  min_volume_eur?: number | string | null;
  max_volume_eur?: number | string | null;
  tonalitaet?: string | null;
};

export async function apiBaseUrl() {
  return getApiBaseUrl();
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = await getApiBaseUrl();
  const response = await fetch(`${baseUrl}${path}`, {
    headers: {
      "content-type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || `Request failed with status ${response.status}`);
  }
  return response.json();
}
