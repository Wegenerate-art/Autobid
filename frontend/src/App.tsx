import { SignIn, UserButton, useAuth, useUser } from "@clerk/react";
import { createContext, FormEvent, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation, useParams } from "react-router-dom";

import {
  apiBaseUrl,
  Bid,
  Business,
  CertificationProfile,
  CpvExpertiseProfile,
  fetchJson,
  setAuthTokenProvider,
  NoBidRuleProfile,
  PastProjectProfile,
  Qualification,
  RequiredLicenseProfile,
  TeamCapacityProfile,
  Tender,
  TenderDetail,
  TenderMatch,
} from "./api";

type DigestSummary = {
  top_tenders: Tender[];
  top_matches: TenderMatch[];
  new_tender_count: number;
  deadline_count: number;
  pipeline: Record<string, number>;
};

type DraftBidsResult = {
  drafted?: Array<{ bid_id: string; match_id: string }>;
  skipped?: number;
  threshold?: number;
};

type EvaluateTendersResult = {
  evaluated_tenders?: number;
  businesses?: number;
  matches?: number;
};

const TENDER_STATUS_OPTIONS = [
  { value: "all", label: "All" },
  { value: "new", label: "New" },
  { value: "reviewed", label: "Reviewed" },
  { value: "bid_generated", label: "Bid Generated" },
  { value: "submitted", label: "Submitted" },
  { value: "won", label: "Won" },
  { value: "lost", label: "Lost" },
];

const BidCountSetterContext = createContext<((count: number | null) => void) | null>(null);

const NAV_ITEMS = [
  { path: "/", label: "Digest" },
  { path: "/matches", label: "Matches" },
  { path: "/tenders", label: "Tenders" },
  { path: "/bids", label: "Bids" },
  { path: "/pipeline", label: "Pipeline" },
  { path: "/profile", label: "Profile" },
  { path: "/master", label: "Master" },
];

function formatTenderStatus(status?: string | null) {
  return TENDER_STATUS_OPTIONS.find((option) => option.value === status)?.label || status || "-";
}

function formatDateTime(value?: string | null) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function formatMatchPercent(score?: number | null, fallback = "Not scored") {
  if (score === null || score === undefined || Number.isNaN(Number(score))) return fallback;
  const normalized = Number(score) > 0 && Number(score) <= 1 ? Number(score) * 100 : Number(score);
  return `${Math.round(normalized)}%`;
}

function formatNumber(value?: number | string | null) {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatRateAndMargin(bid?: Bid | null) {
  const hourlyRate = formatNumber(bid?.hourly_rate_eur);
  const margin = formatNumber(bid?.margin_percent);
  if (hourlyRate === null && margin === null) return null;
  const rateText = hourlyRate === null ? "Rate not set" : `EUR ${hourlyRate.toLocaleString("en-US")}/hr`;
  const marginText = margin === null ? "margin not set" : `${Math.round(margin)}% margin`;
  return `${rateText} - ${marginText}`;
}

function formatMoney(value?: number | string | null) {
  const parsed = formatNumber(value);
  return parsed === null ? "-" : `EUR ${parsed.toLocaleString("en-US")}`;
}

function formatList(values?: string[] | null) {
  return values?.length ? values.join(", ") : "-";
}

function useResource<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loader()
      .then((result) => active && setData(result))
      .catch((err) => active && setError(err.message || "Request failed."))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
    // The caller owns the refresh key; loader is intentionally recreated inline at call sites.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, loading, error, setData, setError };
}

function Shell() {
  const location = useLocation();
  const isBidsPage = location.pathname.startsWith("/bids");
  const [generatedBidCount, setGeneratedBidCount] = useState<number | null>(null);

  return (
    <BidCountSetterContext.Provider value={setGeneratedBidCount}>
      <div className="min-h-screen bg-slate-50 text-slate-950">
        <AppHeader bidCount={generatedBidCount} showBidCount={isBidsPage} />
        <main className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/matches" element={<MatchesPage />} />
            <Route path="/tenders" element={<TendersPage />} />
            <Route path="/tenders/:id" element={<TenderDetailPage />} />
            <Route path="/bids" element={<BidsPage />} />
            <Route path="/pipeline" element={<PipelinePage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/master" element={<MasterPage />} />
          </Routes>
        </main>
      </div>
    </BidCountSetterContext.Provider>
  );
}

function AppHeader({ bidCount, showBidCount }: { bidCount: number | null; showBidCount: boolean }) {
  const countLabel = bidCount === null ? "Bids loading" : `${bidCount} ${bidCount === 1 ? "bid" : "bids"} generated`;
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-4 px-4 py-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
        <Link to="/" className="leading-tight">
          <div className="text-xl font-bold text-slate-950">AutoBid</div>
          <div className="text-sm text-slate-500">Public Tender Dashboard</div>
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <nav className="flex flex-wrap items-center gap-1 text-sm">
            {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 font-medium ${isActive ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`
              }
            >
              {item.label}
            </NavLink>
          ))}
          </nav>
          {showBidCount && <span className="text-sm font-medium text-slate-400">{countLabel}</span>}
          <UserButton />
        </div>
      </div>
    </header>
  );
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">{title}</h2>
      {children}
    </section>
  );
}

function ErrorPanel({ message }: { message: string | null }) {
  if (!message) return null;
  return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{message}</div>;
}

function DashboardPage() {
  const { data, loading, error } = useResource(() => fetchJson<DigestSummary>("/digest/summary"), []);
  if (loading) return <Panel title="Digest">Loading...</Panel>;
  return (
    <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
      <ErrorPanel message={error} />
      <Panel title="Top Matches">
        <TenderList tenders={data?.top_tenders || []} empty="No high-match tenders yet." />
      </Panel>
      <Panel title="Today">
        <div className="grid grid-cols-2 gap-3">
          <Metric label="New tenders" value={data?.new_tender_count || 0} />
          <Metric label="Deadlines" value={data?.deadline_count || 0} />
        </div>
      </Panel>
      <Panel title="Pipeline">
        <StatusGrid pipeline={data?.pipeline || {}} />
      </Panel>
      <Panel title="ADK Matches">
        <MatchList matches={data?.top_matches || []} empty="No ADK matches yet." />
      </Panel>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-slate-200 p-4">
      <div className="text-3xl font-bold">{value}</div>
      <div className="text-sm text-slate-500">{label}</div>
    </div>
  );
}

function TendersPage() {
  const { data, loading, error } = useResource(() => fetchJson<{ tenders: Tender[] }>("/tenders"), []);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const filtered = useMemo(
    () => {
      const tenders = data?.tenders || [];
      return (
      tenders.filter((tender) => {
        const matchesQuery = tender.title.toLowerCase().includes(query.toLowerCase());
        const matchesStatus = status === "all" || tender.status === status;
        return matchesQuery && matchesStatus;
      })
      );
    },
    [query, status, data],
  );

  return (
    <div className="space-y-5">
      <ErrorPanel message={error} />
      <div className="flex flex-wrap gap-3">
        <input className="min-w-72 rounded-md border border-slate-300 px-3 py-2" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search tenders" />
        <select className="rounded-md border border-slate-300 px-3 py-2" value={status} onChange={(event) => setStatus(event.target.value)}>
          {TENDER_STATUS_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select>
      </div>
      <Panel title="Tenders">
        {loading ? "Loading..." : <TenderList tenders={filtered} empty="No tenders match this view." />}
      </Panel>
    </div>
  );
}

function TenderList({ tenders, empty }: { tenders: Tender[]; empty: string }) {
  if (!tenders.length) return <p className="text-sm text-slate-500">{empty}</p>;
  return (
    <div className="divide-y divide-slate-100">
      {tenders.map((tender) => (
        <Link key={tender.id} to={`/tenders/${tender.id}`} className="block rounded-md px-1 py-4 transition hover:bg-slate-50">
          <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_120px] md:items-start">
            <div className="min-w-0">
              <div className="text-base font-medium leading-6 text-slate-950">{tender.title}</div>
              <div className="mt-1 text-sm text-slate-500">{tender.vergabestelle || "Unknown buyer"}</div>
            </div>
            <div className="flex items-center gap-2 md:flex-col md:items-end">
              <div className={`rounded-full px-3 py-1 text-sm font-semibold ${
                tender.match_score === null || tender.match_score === undefined
                  ? "bg-slate-100 text-slate-500"
                  : "bg-emerald-50 text-emerald-700"
              }`}>
                {formatMatchPercent(tender.match_score, "Pending")}
              </div>
              <div className="text-sm text-slate-500">{formatTenderStatus(tender.status)}</div>
            </div>
          </div>
        </Link>
      ))}
    </div>
  );
}

function TenderDetailPage() {
  const { id } = useParams();
  const { data, loading, error, setData, setError } = useResource(() => fetchJson<TenderDetail>(`/tenders/${id}`), [id]);
  const { data: businessData, loading: businessesLoading } = useResource(() => fetchJson<{ businesses: Business[] }>("/businesses"), []);
  const [busy, setBusy] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<(Record<string, unknown> & { recommendation?: string; qualification?: Qualification }) | null>(null);
  const [businessId, setBusinessId] = useState("");
  const [overrideReason, setOverrideReason] = useState("");
  const businesses = businessData?.businesses || [];
  const selectedBusinessId = businessId || businesses[0]?.id || "";

  async function run(path: string, label: string, body?: Record<string, unknown>) {
    setBusy(label);
    setError(null);
    try {
      const result = await fetchJson<Record<string, unknown>>(path, {
        method: "POST",
        ...(body ? { body: JSON.stringify(body) } : {}),
      });
      if (label === "analysis") {
        setAnalysis(result as Record<string, unknown> & { recommendation?: string; qualification?: Qualification });
        setData((prev) => prev ? { ...prev, match_score: Number(result.match_score) } : prev);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
    } finally {
      setBusy(null);
    }
  }

  if (loading) return <Panel title="Tender">Loading...</Panel>;
  if (!data) return <ErrorPanel message={error || "Tender not found."} />;
  const qualification = analysis?.qualification;
  const missingRequirements = qualification?.missing_requirements || [];
  const qualificationGaps = qualification?.qualification_gaps || [];
  const recommendation = analysis?.recommendation || qualification?.recommendation;
  const isSkip = recommendation === "SKIP";
  const isConsider = recommendation === "CONSIDER";
  const hasIncompleteQualification = missingRequirements.length > 0;
  const canGenerate = Boolean(selectedBusinessId && (!isSkip || overrideReason.trim()));
  const parsedDescription = typeof data.parsed_data?.description === "string" ? data.parsed_data.description : "";
  return (
    <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
      <ErrorPanel message={error} />
      <Panel title="Tender">
        <h1 className="text-2xl font-bold">{data.title}</h1>
        <dl className="mt-4 grid gap-3 text-sm">
          <Row label="Buyer" value={data.vergabestelle || "-"} />
          <Row label="CPV" value={formatList(data.cpv_codes?.length ? data.cpv_codes : data.cpv_code ? [data.cpv_code] : [])} />
          <Row label="Value" value={formatMoney(data.contract_value_eur)} />
          <Row label="Location" value={data.location || data.region || "-"} />
          <Row label="Language" value={data.language || "-"} />
          <Row label="Required certs" value={formatList(data.required_certifications)} />
          <Row label="Status" value={formatTenderStatus(data.status)} />
          <Row label="Match" value={formatMatchPercent(data.match_score, "Not analysed")} />
        </dl>
        {parsedDescription && <p className="mt-4 text-sm leading-6 text-slate-600">{parsedDescription}</p>}
        {data.url && <a className="mt-4 inline-block text-sm font-medium text-blue-700" href={data.url} target="_blank" rel="noreferrer">View source</a>}
      </Panel>
      <Panel title="Actions">
        <div className="flex flex-col gap-3">
          <label className="grid gap-1 text-sm">
            <span className="font-medium text-slate-600">Business</span>
            <select
              className="rounded-md border border-slate-300 px-3 py-2"
              disabled={businessesLoading || !!busy}
              value={selectedBusinessId}
              onChange={(event) => setBusinessId(event.target.value)}
            >
              {businesses.map((business) => <option key={business.id} value={business.id}>{business.name}</option>)}
            </select>
          </label>
          {(isSkip || isConsider || hasIncompleteQualification) && (
            <div className={`rounded-md border p-3 text-sm ${isSkip ? "border-red-200 bg-red-50 text-red-700" : "border-amber-200 bg-amber-50 text-amber-700"}`}>
              <div className="font-semibold">{isSkip ? "Bid generation blocked" : "Qualification needs review"}</div>
              {qualificationGaps.map((gap) => <div key={gap}>Gap: {gap}</div>)}
              {missingRequirements.map((item) => <div key={item}>Missing: {item}</div>)}
            </div>
          )}
          {isSkip && (
            <label className="grid gap-1 text-sm">
              <span className="font-medium text-slate-600">Override reason</span>
              <textarea
                className="min-h-24 rounded-md border border-slate-300 px-3 py-2"
                value={overrideReason}
                onChange={(event) => setOverrideReason(event.target.value)}
                placeholder="Explain why this SKIP tender should still receive a draft."
              />
            </label>
          )}
          <button className="rounded-md bg-slate-900 px-4 py-2 text-white disabled:bg-slate-400" disabled={!!busy || !selectedBusinessId} onClick={() => run(`/businesses/${selectedBusinessId}/analyse/${data.id}`, "analysis")}>{busy === "analysis" ? "Analysing..." : "Analyse"}</button>
          <button
            className="rounded-md bg-blue-700 px-4 py-2 text-white disabled:bg-blue-300"
            disabled={!!busy || !canGenerate}
            onClick={() => run(
              `/businesses/${selectedBusinessId}/generate-bid/${data.id}`,
              "bid",
              overrideReason.trim() ? { override_reason: overrideReason.trim() } : undefined,
            )}
          >
            {busy === "bid" ? "Generating..." : "Generate Bid"}
          </button>
          {!businesses.length && <p className="text-sm text-slate-500">Create a business profile before analysis or bid generation.</p>}
        </div>
      </Panel>
      {analysis && (
        <Panel title="Analysis">
          <pre className="whitespace-pre-wrap text-sm">{JSON.stringify(analysis, null, 2)}</pre>
        </Panel>
      )}
    </div>
  );
}

function recommendationClass(recommendation?: string | null) {
  if (recommendation === "PURSUE") return "border-emerald-300 bg-emerald-50 text-emerald-700";
  if (recommendation === "CONSIDER") return "border-amber-300 bg-amber-50 text-amber-700";
  return "border-slate-300 bg-slate-50 text-slate-600";
}

function MatchList({ matches, empty }: { matches: TenderMatch[]; empty: string }) {
  if (!matches.length) return <p className="text-sm text-slate-500">{empty}</p>;
  return (
    <div className="divide-y divide-slate-100">
      {matches.map((match) => (
        <div key={match.id} className="grid gap-3 px-2 py-4 transition hover:bg-slate-50 lg:grid-cols-[minmax(0,1fr)_220px]">
          <div className="min-w-0">
            <Link to={`/tenders/${match.tender_id}`} className="block break-words text-base font-semibold leading-6 text-slate-950 hover:text-blue-700">
              {match.tender_title || match.tender_id}
            </Link>
            <div className="mt-1 text-sm text-slate-500">{match.business || match.business_id}</div>
            {match.reasoning && <p className="mt-2 text-sm text-slate-600">{match.reasoning}</p>}
          </div>
          <div className="flex flex-wrap items-start gap-2 lg:justify-end">
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-sm font-semibold text-emerald-700">{formatMatchPercent(match.fit_score)}</span>
            <span className={`rounded-full border px-3 py-1 text-sm ${recommendationClass(match.recommendation)}`}>{match.recommendation}</span>
            <span className="rounded-full border border-slate-200 px-3 py-1 text-sm text-slate-600">{match.status}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function MatchesPage() {
  const { data, loading, error, setData, setError } = useResource(() => fetchJson<{ matches: TenderMatch[] }>("/adk/matches"), []);
  const [busy, setBusy] = useState<string | null>(null);
  const [workflowMessage, setWorkflowMessage] = useState<string | null>(null);
  const matches = data?.matches || [];
  const pursueMatches = matches.filter((match) => match.recommendation === "PURSUE");
  const draftReadyMatches = pursueMatches.filter((match) => ["ready_for_draft", "evaluated"].includes(match.status));

  async function runWorkflow(path: string, label: string) {
    setBusy(label);
    setError(null);
    setWorkflowMessage(null);
    try {
      const result = await fetchJson<DraftBidsResult | EvaluateTendersResult>(path, { method: "POST" });
      const refreshed = await fetchJson<{ matches: TenderMatch[] }>("/adk/matches");
      setData(refreshed);
      if (label === "draft") {
        const draftedCount = (result as DraftBidsResult).drafted?.length || 0;
        const skippedCount = (result as DraftBidsResult).skipped || 0;
        const threshold = (result as DraftBidsResult).threshold || 75;
        setWorkflowMessage(
          draftedCount
            ? `Drafted ${draftedCount} bid${draftedCount === 1 ? "" : "s"}; skipped ${skippedCount}.`
            : `No bids drafted. Drafting requires PURSUE matches at ${threshold}% or higher that have not already been drafted.`,
        );
      } else {
        const evaluated = result as EvaluateTendersResult;
        setWorkflowMessage(`Evaluated ${evaluated.evaluated_tenders || 0} tenders across ${evaluated.businesses || 0} business profiles.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workflow failed.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-5">
      <ErrorPanel message={error} />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-950">Matches</h1>
          <p className="mt-1 text-sm text-slate-500">
            {pursueMatches.length} PURSUE, {matches.length - pursueMatches.length} review-only or skipped
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
        <button className="h-10 rounded-md bg-slate-900 px-4 text-sm font-medium text-white disabled:bg-slate-400" disabled={!!busy} onClick={() => runWorkflow("/adk/workflows/evaluate-tenders", "evaluate")}>
          {busy === "evaluate" ? "Evaluating..." : "Evaluate Tenders"}
        </button>
        <button
          className="h-10 rounded-md bg-blue-700 px-4 text-sm font-medium text-white disabled:cursor-not-allowed disabled:bg-blue-300"
          disabled={!!busy || draftReadyMatches.length === 0}
          onClick={() => runWorkflow("/adk/workflows/draft-bids", "draft")}
          title={draftReadyMatches.length === 0 ? "No PURSUE matches are ready for drafting." : undefined}
        >
          {busy === "draft" ? "Drafting..." : `Draft PURSUE Matches (${draftReadyMatches.length})`}
        </button>
        </div>
      </div>
      {workflowMessage && (
        <div className="rounded-md border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
          {workflowMessage}
        </div>
      )}
      <Panel title={`Client-Tender Matches (${matches.length})`}>
        {loading ? "Loading..." : <MatchList matches={matches} empty="No matches have been evaluated yet." />}
      </Panel>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="grid grid-cols-[110px_1fr] gap-3"><dt className="text-slate-500">{label}</dt><dd>{value}</dd></div>;
}

function BidsPage() {
  const { data, loading, error, setError } = useResource(() => fetchJson<{ bids: Bid[] }>("/bids"), []);
  const [apiUrl, setApiUrl] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedBid, setSelectedBid] = useState<Bid | null>(null);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "failed">("idle");
  const [actionStatus, setActionStatus] = useState<string | null>(null);
  const setBidHeaderCount = useContext(BidCountSetterContext);

  useEffect(() => { apiBaseUrl().then(setApiUrl); }, []);

  const bids = data?.bids || [];
  const activeId = selectedId && bids.some((bid) => bid.id === selectedId) ? selectedId : bids[0]?.id || null;

  useEffect(() => () => setBidHeaderCount?.(null), [setBidHeaderCount]);
  useEffect(() => { setBidHeaderCount?.(bids.length); }, [bids.length, setBidHeaderCount]);

  useEffect(() => {
    if (!activeId) return;
    let active = true;
    fetchJson<Bid>(`/bids/${activeId}`)
      .then((result) => active && setSelectedBid(result))
      .catch((err) => active && setError(err.message || "Unable to load bid detail."))
    return () => {
      active = false;
    };
  }, [activeId, setError]);

  async function copyBidText() {
    const text = selectedBid?.bid_text;
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("failed");
    }
  }

  async function runBidWorkflow(path: string, label: string) {
    if (!activeId) return;
    setActionStatus(label);
    setError(null);
    try {
      const result = await fetchJson<Record<string, unknown>>(path, { method: "POST" });
      if (label === "approve") {
        setSelectedBid((current) => current ? { ...current, status: String(result.status || current.status) } : current);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workflow action failed.");
    } finally {
      setActionStatus(null);
    }
  }

  const selectedSummary = selectedBid?.id === activeId ? selectedBid : bids.find((bid) => bid.id === activeId) || null;
  const detailLoading = Boolean(activeId && selectedBid?.id !== activeId);
  const selectedRef = selectedSummary?.tender_external_id || selectedSummary?.tender_id;
  const pdfPath = selectedSummary?.pdf_download_url || (selectedSummary ? `/bids/${selectedSummary.id}/download.pdf` : null);
  const pdfHref = apiUrl && pdfPath ? `${apiUrl}${pdfPath}` : undefined;
  const rateAndMargin = formatRateAndMargin(selectedSummary);

  return (
    <div className="space-y-5">
      <ErrorPanel message={error} />
      {loading ? "Loading..." : (
        <div className="grid gap-6 xl:grid-cols-[minmax(320px,0.82fr)_minmax(0,1.18fr)]">
          <section className="min-w-0">
            <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">Generated Bids</h2>
            <div className="space-y-3 xl:max-h-[calc(100vh-190px)] xl:overflow-auto xl:pr-1">
              {bids.map((bid) => (
                <button
                  key={bid.id}
                  onClick={() => {
                    setCopyStatus("idle");
                    setSelectedId(bid.id);
                  }}
                  className={`w-full rounded-md border bg-white p-4 text-left transition ${
                    activeId === bid.id ? "border-blue-600 shadow-sm" : "border-slate-200 hover:border-slate-300 hover:bg-white"
                  }`}
                >
                  <div className="line-clamp-3 break-words text-base font-semibold leading-6">{bid.tender_title || bid.tender_id}</div>
                  <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
                    <span className="rounded-full border border-yellow-300 bg-yellow-50 px-2 py-0.5 text-yellow-700">{bid.status}</span>
                    <span className="font-semibold text-emerald-600">{formatMatchPercent(bid.match_score, "PDF ready")}</span>
                  </div>
                  <div className="mt-2 text-sm text-slate-500">{formatDateTime(bid.created_at)}</div>
                </button>
              ))}
              {!bids.length && <p className="rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-500">No generated bids yet.</p>}
            </div>
          </section>

          <section className="min-w-0 space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Bid Detail</h2>
            <div className="rounded-md border border-slate-200 bg-white p-4 sm:p-5">
              {selectedSummary ? (
                <>
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0">
                      <h3 className="break-words text-lg font-bold leading-7 sm:text-xl">{selectedSummary.tender_title || selectedSummary.tender_id}</h3>
                      <p className="mt-3 text-sm text-slate-600">Ref: {selectedRef}</p>
                      <p className="text-sm text-slate-600">Match score: <span className="font-semibold text-emerald-700">{formatMatchPercent(selectedSummary.match_score, "Pending")}</span></p>
                      {selectedSummary.recommendation && <p className="text-sm text-slate-600">Recommendation: <span className="font-semibold">{selectedSummary.recommendation}</span></p>}
                      {selectedSummary.override_used && <p className="text-sm text-red-700">Override used: {selectedSummary.override_reason || "No reason stored"}</p>}
                      {rateAndMargin && <p className="text-sm text-slate-600">Rate: {rateAndMargin}</p>}
                      <p className="text-sm text-slate-600">Generated: {formatDateTime(selectedSummary.created_at)}</p>
                    </div>
                    <span className="shrink-0 rounded-full border border-yellow-300 bg-yellow-50 px-3 py-1 text-sm text-yellow-700">{selectedSummary.status}</span>
                  </div>
                  {selectedSummary.business && <p className="mt-2 text-sm text-slate-600">Business: {selectedSummary.business}</p>}
                  <div className="mt-5 grid gap-3 sm:grid-cols-3">
                    <Link className="flex h-11 items-center justify-center rounded-md border border-blue-200 px-4 text-center text-blue-700" to={`/tenders/${selectedSummary.tender_id}`}>View tender →</Link>
                    <button
                      className="h-11 rounded-md border border-slate-300 px-4 text-center disabled:cursor-not-allowed disabled:text-slate-400"
                      disabled={!selectedBid?.bid_text}
                      onClick={copyBidText}
                    >
                      {copyStatus === "copied" ? "Copied" : copyStatus === "failed" ? "Copy failed" : "Copy text"}
                    </button>
                    <a
                      className={`flex h-11 items-center justify-center rounded-md px-4 text-center text-white ${pdfHref ? "bg-blue-600" : "pointer-events-none bg-blue-300"}`}
                      download
                      href={pdfHref}
                    >
                      Download .pdf
                    </a>
                  </div>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <button
                      className="h-11 rounded-md border border-slate-300 px-4 text-center disabled:cursor-not-allowed disabled:text-slate-400"
                      disabled={!activeId || !!actionStatus}
                      onClick={() => runBidWorkflow(`/adk/workflows/submission-dry-run/${activeId}`, "dry-run")}
                    >
                      {actionStatus === "dry-run" ? "Checking..." : "Run Dry-Run"}
                    </button>
                    <button
                      className="h-11 rounded-md bg-emerald-700 px-4 text-center text-white disabled:bg-emerald-300"
                      disabled={!activeId || !!actionStatus}
                      onClick={() => runBidWorkflow(`/adk/approvals/${activeId}/approve-submission`, "approve")}
                    >
                      {actionStatus === "approve" ? "Approving..." : "Approve For Submission"}
                    </button>
                  </div>
                </>
              ) : (
                <p className="text-sm text-slate-500">Select a bid to review.</p>
              )}
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-4 sm:p-5">
              <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">Bid Content</h3>
              {detailLoading ? (
                <p className="text-sm text-slate-500">Loading bid content...</p>
              ) : (
                <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap break-words rounded-md bg-slate-50 p-4 font-mono text-xs leading-6 text-slate-800">{selectedBid?.bid_text || "No bid content stored for this draft."}</pre>
              )}
            </div>
            {selectedBid?.qualification && (
              <div className="rounded-md border border-slate-200 bg-white p-4 sm:p-5">
                <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">Qualification Snapshot</h3>
                <div className="space-y-2 text-sm text-slate-700">
                  <p>Eligible: {selectedBid.qualification.eligible ? "yes" : "no"}</p>
                  <p>Confidence: {formatMatchPercent(selectedBid.qualification.confidence, "-")}</p>
                  {(selectedBid.qualification.qualification_gaps || []).map((gap) => <p key={gap}>Gap: {gap}</p>)}
                  {(selectedBid.qualification.missing_requirements || []).map((item) => <p key={item}>Missing: {item}</p>)}
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

function PipelinePage() {
  const { data, loading, error } = useResource(() => fetchJson<{ tenders: Tender[] }>("/tenders"), []);
  const grouped = useMemo(() => {
    const groups: Record<string, Tender[]> = {};
    for (const tender of data?.tenders || []) {
      groups[tender.status] = [...(groups[tender.status] || []), tender];
    }
    return groups;
  }, [data]);
  return (
    <div className="space-y-5">
      <ErrorPanel message={error} />
      {loading ? "Loading..." : <StatusGrid pipeline={Object.fromEntries(Object.entries(grouped).map(([key, value]) => [key, value.length]))} />}
      <div className="grid gap-4 lg:grid-cols-3">
        {Object.entries(grouped).map(([status, tenders]) => <Panel key={status} title={formatTenderStatus(status)}><TenderList tenders={tenders} empty="Empty" /></Panel>)}
      </div>
    </div>
  );
}

function StatusGrid({ pipeline }: { pipeline: Record<string, number> }) {
  const statuses = TENDER_STATUS_OPTIONS.filter((status) => status.value !== "all");

  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
      {statuses.map((status) => <Metric key={status.value} label={status.label} value={pipeline[status.value] || 0} />)}
    </div>
  );
}

const inputClass = "rounded-md border border-slate-300 px-3 py-2";

function splitList(value: string) {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function optionalNumber(value: FormDataEntryValue | number | string | null | undefined) {
  if (value === null || value === undefined || value === "") return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function optionalText(value?: string | null) {
  const text = String(value || "").trim();
  return text || undefined;
}

function updateRow<T>(rows: T[], index: number, patch: Partial<T>) {
  return rows.map((row, rowIndex) => rowIndex === index ? { ...row, ...patch } : row);
}

function removeRow<T>(rows: T[], index: number) {
  return rows.filter((_, rowIndex) => rowIndex !== index);
}

function RowActions({ onRemove }: { onRemove: () => void }) {
  return (
    <button type="button" className="rounded-md border border-red-200 px-3 py-2 text-sm text-red-700" onClick={onRemove}>
      Remove
    </button>
  );
}

function emptyBusinessProfile(): Business {
  return {
    id: "new",
    name: "",
    branche: "",
    region: "",
    cpv_codes: [],
    certifications: [],
    past_projects: [],
    served_regions: [],
    cpv_expertise: [],
    team_capacity: {},
    languages: [],
    required_licenses: [],
    no_bid_rules: [],
  };
}

function ProfilePage() {
  const { data, loading, error, setData, setError } = useResource(() => fetchJson<{ businesses: Business[] }>("/businesses"), []);
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [creating, setCreating] = useState(false);
  const businesses = data?.businesses || [];
  const selectedBusiness = businesses.find((business) => business.id === selectedBusinessId) || businesses[0];
  const business = creating || !selectedBusiness ? emptyBusinessProfile() : selectedBusiness;

  if (loading) return <Panel title="Profile">Loading...</Panel>;
  return (
    <BusinessProfileForm
      key={creating ? "new" : business.id}
      business={business}
      businesses={businesses}
      creating={creating || !selectedBusiness}
      error={error}
      setData={setData}
      setError={setError}
      onCreateNew={() => {
        setCreating(true);
        setSelectedBusinessId("");
      }}
      onCancelCreate={() => setCreating(false)}
      onSelectBusiness={(businessId) => {
        setCreating(false);
        setSelectedBusinessId(businessId);
      }}
    />
  );
}

type BusinessProfileFormProps = {
  business: Business;
  businesses: Business[];
  creating: boolean;
  error: string | null;
  setData: (data: { businesses: Business[] }) => void;
  setError: (message: string | null) => void;
  onCreateNew: () => void;
  onCancelCreate: () => void;
  onSelectBusiness: (businessId: string) => void;
};

function BusinessProfileForm({
  business,
  businesses,
  creating,
  error,
  setData,
  setError,
  onCreateNew,
  onCancelCreate,
  onSelectBusiness,
}: BusinessProfileFormProps) {
  const [saving, setSaving] = useState(false);
  const [certifications, setCertifications] = useState<CertificationProfile[]>(() => business.certifications || []);
  const [pastProjects, setPastProjects] = useState<PastProjectProfile[]>(() => business.past_projects || []);
  const [servedRegionsText, setServedRegionsText] = useState(() => (business.served_regions || []).join(", "));
  const [cpvExpertise, setCpvExpertise] = useState<CpvExpertiseProfile[]>(() => business.cpv_expertise || []);
  const [teamCapacity, setTeamCapacity] = useState<TeamCapacityProfile>(() => business.team_capacity || {});
  const [languagesText, setLanguagesText] = useState(() => (business.languages || []).join(", "));
  const [requiredLicenses, setRequiredLicenses] = useState<RequiredLicenseProfile[]>(() => business.required_licenses || []);
  const [noBidRules, setNoBidRules] = useState<NoBidRuleProfile[]>(() => business.no_bid_rules || []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSaving(true);
    try {
      const cleanedCertifications = certifications
        .filter((item) => optionalText(item.name))
        .map((item) => ({
          name: optionalText(item.name) || "",
          issuer: optionalText(item.issuer),
          valid_until: optionalText(item.valid_until),
          notes: optionalText(item.notes),
        }));
      const cleanedProjects = pastProjects
        .filter((item) => optionalText(item.title))
        .map((item) => ({
          title: optionalText(item.title) || "",
          client: optionalText(item.client),
          sector: optionalText(item.sector),
          region: optionalText(item.region),
          cpv_codes: item.cpv_codes || [],
          value_eur: optionalNumber(item.value_eur),
          year: optionalNumber(item.year),
          summary: optionalText(item.summary),
        }));
      const cleanedCpvExpertise = cpvExpertise
        .filter((item) => optionalText(item.code))
        .map((item) => ({
          code: optionalText(item.code) || "",
          label: optionalText(item.label),
          confidence: optionalText(item.confidence),
          experience_level: optionalText(item.experience_level),
          project_count: optionalNumber(item.project_count),
          notes: optionalText(item.notes),
          verification_status: optionalText(item.verification_status),
        }));
      const cleanedLicenses = requiredLicenses
        .filter((item) => optionalText(item.name))
        .map((item) => ({
          name: optionalText(item.name) || "",
          jurisdiction: optionalText(item.jurisdiction),
          valid_until: optionalText(item.valid_until),
          notes: optionalText(item.notes),
        }));
      const cleanedNoBidRules = noBidRules
        .filter((item) => optionalText(item.rule_type))
        .map((item) => ({
          rule_type: optionalText(item.rule_type) || "",
          value: optionalText(item.value),
          reason: optionalText(item.reason),
        }));
      const cleanedTeamCapacity = {
        team_size: optionalNumber(teamCapacity.team_size),
        available_fte: optionalNumber(teamCapacity.available_fte),
        max_parallel_bids: optionalNumber(teamCapacity.max_parallel_bids),
        delivery_capacity_notes: optionalText(teamCapacity.delivery_capacity_notes),
      };
      const updated = await fetchJson<Business>(creating ? "/businesses" : `/businesses/${business.id}`, {
        method: creating ? "POST" : "PUT",
        body: JSON.stringify({
          name: optionalText(String(form.get("name") || "")) || "",
          branche: optionalText(String(form.get("branche") || "")) || "",
          region: optionalText(String(form.get("region") || "")) || "",
          cpv_codes: String(form.get("cpv_codes") || "").split(",").map((item) => item.trim()).filter(Boolean),
          stundensatz_eur: optionalNumber(form.get("stundensatz_eur")),
          marge_prozent: optionalNumber(form.get("marge_prozent")),
          min_volume_eur: optionalNumber(form.get("min_volume_eur")),
          max_volume_eur: optionalNumber(form.get("max_volume_eur")),
          tonalitaet: optionalText(String(form.get("tonalitaet") || "")),
          certifications: cleanedCertifications,
          past_projects: cleanedProjects,
          served_regions: splitList(servedRegionsText),
          cpv_expertise: cleanedCpvExpertise,
          team_capacity: cleanedTeamCapacity,
          languages: splitList(languagesText),
          required_licenses: cleanedLicenses,
          no_bid_rules: cleanedNoBidRules,
        }),
      });
      setData({
        businesses: creating
          ? [...businesses, updated]
          : businesses.map((item) => item.id === updated.id ? updated : item),
      });
      onSelectBusiness(updated.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Panel title="Profile">
      <ErrorPanel message={error} />
      <div className="mb-5 flex flex-wrap items-end gap-3">
        {businesses.length > 0 && (
          <label className="grid gap-1 text-sm">
            <span className="font-medium text-slate-600">Business</span>
            <select
              className={inputClass}
              value={creating ? "" : business.id}
              onChange={(event) => onSelectBusiness(event.target.value)}
            >
              {creating && <option value="">New business</option>}
              {businesses.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
        )}
        <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={onCreateNew}>
          New business
        </button>
        {creating && businesses.length > 0 && (
          <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={onCancelCreate}>
            Cancel
          </button>
        )}
      </div>
      <form className="space-y-6" onSubmit={submit}>
        <div className="grid gap-4 md:grid-cols-2">
          {["name", "branche", "region", "stundensatz_eur", "marge_prozent", "min_volume_eur", "max_volume_eur", "tonalitaet"].map((field) => (
            <label key={field} className="grid gap-1 text-sm">
              <span className="font-medium text-slate-600">{field}</span>
              <input
                name={field}
                defaultValue={String((business as unknown as Record<string, unknown>)[field] || "")}
                className={inputClass}
                required={["name", "branche", "region"].includes(field)}
              />
            </label>
          ))}
          <label className="grid gap-1 text-sm md:col-span-2">
            <span className="font-medium text-slate-600">cpv_codes</span>
            <input name="cpv_codes" defaultValue={business.cpv_codes.join(", ")} className={inputClass} />
          </label>
          <label className="grid gap-1 text-sm">
            <span className="font-medium text-slate-600">served_regions</span>
            <input value={servedRegionsText} onChange={(event) => setServedRegionsText(event.target.value)} className={inputClass} />
          </label>
          <label className="grid gap-1 text-sm">
            <span className="font-medium text-slate-600">languages</span>
            <input value={languagesText} onChange={(event) => setLanguagesText(event.target.value)} className={inputClass} />
          </label>
        </div>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Certifications</h3>
            <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={() => setCertifications([...certifications, { name: "" }])}>Add</button>
          </div>
          {certifications.map((item, index) => (
            <div key={index} className="grid gap-3 rounded-md border border-slate-200 p-3 md:grid-cols-5">
              <input className={inputClass} placeholder="Name" value={item.name || ""} onChange={(event) => setCertifications(updateRow(certifications, index, { name: event.target.value }))} />
              <input className={inputClass} placeholder="Issuer" value={item.issuer || ""} onChange={(event) => setCertifications(updateRow(certifications, index, { issuer: event.target.value }))} />
              <input className={inputClass} placeholder="Valid until" value={item.valid_until || ""} onChange={(event) => setCertifications(updateRow(certifications, index, { valid_until: event.target.value }))} />
              <input className={inputClass} placeholder="Notes" value={item.notes || ""} onChange={(event) => setCertifications(updateRow(certifications, index, { notes: event.target.value }))} />
              <RowActions onRemove={() => setCertifications(removeRow(certifications, index))} />
            </div>
          ))}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Past Projects</h3>
            <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={() => setPastProjects([...pastProjects, { title: "", cpv_codes: [] }])}>Add</button>
          </div>
          {pastProjects.map((item, index) => (
            <div key={index} className="grid gap-3 rounded-md border border-slate-200 p-3 md:grid-cols-4">
              <input className={inputClass} placeholder="Title" value={item.title || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { title: event.target.value }))} />
              <input className={inputClass} placeholder="Client" value={item.client || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { client: event.target.value }))} />
              <input className={inputClass} placeholder="Sector" value={item.sector || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { sector: event.target.value }))} />
              <input className={inputClass} placeholder="Region" value={item.region || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { region: event.target.value }))} />
              <input className={inputClass} placeholder="CPV codes" value={(item.cpv_codes || []).join(", ")} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { cpv_codes: splitList(event.target.value) }))} />
              <input className={inputClass} placeholder="Value EUR" value={item.value_eur || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { value_eur: event.target.value }))} />
              <input className={inputClass} placeholder="Year" value={item.year || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { year: event.target.value }))} />
              <input className={inputClass} placeholder="Summary" value={item.summary || ""} onChange={(event) => setPastProjects(updateRow(pastProjects, index, { summary: event.target.value }))} />
              <div className="md:col-span-4"><RowActions onRemove={() => setPastProjects(removeRow(pastProjects, index))} /></div>
            </div>
          ))}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">CPV Expertise</h3>
            <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={() => setCpvExpertise([...cpvExpertise, { code: "", confidence: "medium", verification_status: "verified" }])}>Add</button>
          </div>
          {cpvExpertise.map((item, index) => (
            <div key={index} className="grid gap-3 rounded-md border border-slate-200 p-3 md:grid-cols-4">
              <input className={inputClass} placeholder="Code" value={item.code || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { code: event.target.value }))} />
              <input className={inputClass} placeholder="Label" value={item.label || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { label: event.target.value }))} />
              <select className={inputClass} value={item.confidence || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { confidence: event.target.value }))}>
                <option value="">Confidence</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
              </select>
              <input className={inputClass} placeholder="Experience level" value={item.experience_level || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { experience_level: event.target.value }))} />
              <input className={inputClass} placeholder="Project count" value={item.project_count || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { project_count: event.target.value }))} />
              <select className={inputClass} value={item.verification_status || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { verification_status: event.target.value }))}>
                <option value="">Verification</option>
                <option value="verified">verified</option>
                <option value="assumed_unverified">assumed_unverified</option>
              </select>
              <input className={inputClass} placeholder="Notes" value={item.notes || ""} onChange={(event) => setCpvExpertise(updateRow(cpvExpertise, index, { notes: event.target.value }))} />
              <RowActions onRemove={() => setCpvExpertise(removeRow(cpvExpertise, index))} />
            </div>
          ))}
        </section>

        <section className="grid gap-3 md:grid-cols-4">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500 md:col-span-4">Team Capacity</h3>
          <input className={inputClass} placeholder="Team size" value={teamCapacity.team_size || ""} onChange={(event) => setTeamCapacity({ ...teamCapacity, team_size: event.target.value })} />
          <input className={inputClass} placeholder="Available FTE" value={teamCapacity.available_fte || ""} onChange={(event) => setTeamCapacity({ ...teamCapacity, available_fte: event.target.value })} />
          <input className={inputClass} placeholder="Max parallel bids" value={teamCapacity.max_parallel_bids || ""} onChange={(event) => setTeamCapacity({ ...teamCapacity, max_parallel_bids: event.target.value })} />
          <input className={inputClass} placeholder="Capacity notes" value={teamCapacity.delivery_capacity_notes || ""} onChange={(event) => setTeamCapacity({ ...teamCapacity, delivery_capacity_notes: event.target.value })} />
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Required Licenses</h3>
            <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={() => setRequiredLicenses([...requiredLicenses, { name: "" }])}>Add</button>
          </div>
          {requiredLicenses.map((item, index) => (
            <div key={index} className="grid gap-3 rounded-md border border-slate-200 p-3 md:grid-cols-5">
              <input className={inputClass} placeholder="Name" value={item.name || ""} onChange={(event) => setRequiredLicenses(updateRow(requiredLicenses, index, { name: event.target.value }))} />
              <input className={inputClass} placeholder="Jurisdiction" value={item.jurisdiction || ""} onChange={(event) => setRequiredLicenses(updateRow(requiredLicenses, index, { jurisdiction: event.target.value }))} />
              <input className={inputClass} placeholder="Valid until" value={item.valid_until || ""} onChange={(event) => setRequiredLicenses(updateRow(requiredLicenses, index, { valid_until: event.target.value }))} />
              <input className={inputClass} placeholder="Notes" value={item.notes || ""} onChange={(event) => setRequiredLicenses(updateRow(requiredLicenses, index, { notes: event.target.value }))} />
              <RowActions onRemove={() => setRequiredLicenses(removeRow(requiredLicenses, index))} />
            </div>
          ))}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">No-Bid Rules</h3>
            <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm" onClick={() => setNoBidRules([...noBidRules, { rule_type: "" }])}>Add</button>
          </div>
          {noBidRules.map((item, index) => (
            <div key={index} className="grid gap-3 rounded-md border border-slate-200 p-3 md:grid-cols-4">
              <input className={inputClass} placeholder="Rule type" value={item.rule_type || ""} onChange={(event) => setNoBidRules(updateRow(noBidRules, index, { rule_type: event.target.value }))} />
              <input className={inputClass} placeholder="Value" value={item.value || ""} onChange={(event) => setNoBidRules(updateRow(noBidRules, index, { value: event.target.value }))} />
              <input className={inputClass} placeholder="Reason" value={item.reason || ""} onChange={(event) => setNoBidRules(updateRow(noBidRules, index, { reason: event.target.value }))} />
              <RowActions onRemove={() => setNoBidRules(removeRow(noBidRules, index))} />
            </div>
          ))}
        </section>

        <button className="rounded-md bg-slate-900 px-4 py-2 text-white disabled:bg-slate-400" disabled={saving}>{saving ? "Saving..." : creating ? "Create business" : "Save"}</button>
      </form>
    </Panel>
  );
}

function MasterPage() {
  const { data, loading, error } = useResource(() => fetchJson<{ clients: Array<Record<string, string>> }>("/master/clients"), []);
  return (
    <Panel title="Master">
      <ErrorPanel message={error} />
      {loading ? "Loading..." : (
        <div className="divide-y divide-slate-100">
          {(data?.clients || []).map((client) => (
            <div key={client.name || client.host} className="grid gap-2 py-3 md:grid-cols-[1fr_auto]">
              <div>
                <div className="font-medium">{client.name || client.host}</div>
                <div className="text-sm text-slate-500">{client.last_update_status || "unknown"}</div>
              </div>
              <div className="flex gap-2 text-sm">
                {client.app_url && <a className="text-blue-700" href={client.app_url}>App</a>}
                {client.health_url && <a className="text-blue-700" href={client.health_url}>Health</a>}
                {client.uptime_url && <a className="text-blue-700" href={client.uptime_url}>Uptime</a>}
              </div>
            </div>
          ))}
          {!data?.clients?.length && <p className="text-sm text-slate-500">No clients configured.</p>}
        </div>
      )}
    </Panel>
  );
}

function SignInView() {
  return <div className="flex min-h-screen items-center justify-center bg-slate-50 px-6"><SignIn /></div>;
}

function LoadingView() {
  return <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading AutoBid...</div>;
}

export default function App() {
  const { getToken } = useAuth();
  const { isLoaded, isSignedIn } = useUser();
  useEffect(() => {
    setAuthTokenProvider((options) => getToken(options));
    return () => setAuthTokenProvider(null);
  }, [getToken]);
  if (!isLoaded) return <LoadingView />;
  if (!isSignedIn) return <SignInView />;
  return <BrowserRouter><Shell /></BrowserRouter>;
}
