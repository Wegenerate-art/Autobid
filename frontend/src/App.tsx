import { SignIn, UserButton, useUser } from "@clerk/react";
import { createContext, FormEvent, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation, useParams } from "react-router-dom";

import { apiBaseUrl, Bid, Customer, fetchJson, Tender, TenderDetail } from "./api";

type DigestSummary = {
  top_tenders: Tender[];
  new_tender_count: number;
  deadline_count: number;
  pipeline: Record<string, number>;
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
        {isBidsPage ? <BidsHeader count={generatedBidCount} /> : <DefaultHeader />}
        <main className={`mx-auto px-6 py-8 ${isBidsPage ? "max-w-[1360px]" : "max-w-[1540px]"}`}>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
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

function DefaultHeader() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1540px] items-center justify-between px-6 py-4">
        <Link to="/" className="font-bold">AutoBid</Link>
        <nav className="flex flex-wrap items-center gap-2 text-sm">
          {["/", "/tenders", "/bids", "/pipeline", "/profile", "/master"].map((path) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/"}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 ${isActive ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`
              }
            >
              {path === "/" ? "Digest" : path.slice(1).replace("-", " ")}
            </NavLink>
          ))}
        </nav>
        <UserButton />
      </div>
    </header>
  );
}

function BidsHeader({ count }: { count: number | null }) {
  const countLabel = count === null ? "bids generated" : `${count} ${count === 1 ? "bid" : "bids"} generated`;
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1780px] items-center justify-between px-7 py-5">
        <Link to="/" className="leading-tight">
          <div className="text-2xl font-bold text-slate-950">AutoBid</div>
          <div className="text-base text-slate-500">Public Tender Dashboard</div>
        </Link>
        <div className="flex items-center gap-5 text-base">
          <nav className="flex items-center gap-2">
            <NavLink
              to="/tenders"
              className={({ isActive }) =>
                `rounded-md px-4 py-2 ${isActive ? "bg-slate-100 font-semibold text-slate-950" : "text-slate-600 hover:bg-slate-100"}`
              }
            >
              Tenders
            </NavLink>
            <NavLink
              to="/bids"
              className={({ isActive }) =>
                `rounded-md px-4 py-2 ${isActive ? "bg-slate-100 font-semibold text-slate-950" : "text-slate-600 hover:bg-slate-100"}`
              }
            >
              Bids
            </NavLink>
          </nav>
          <span className="text-slate-400">{countLabel}</span>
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
  const [busy, setBusy] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<Record<string, unknown> | null>(null);

  async function run(path: string, label: string) {
    setBusy(label);
    setError(null);
    try {
      const result = await fetchJson<Record<string, unknown>>(path, { method: "POST" });
      if (label === "analysis") {
        setAnalysis(result);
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
  return (
    <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
      <ErrorPanel message={error} />
      <Panel title="Tender">
        <h1 className="text-2xl font-bold">{data.title}</h1>
        <dl className="mt-4 grid gap-3 text-sm">
          <Row label="Buyer" value={data.vergabestelle || "-"} />
          <Row label="CPV" value={data.cpv_code || "-"} />
          <Row label="Status" value={formatTenderStatus(data.status)} />
          <Row label="Match" value={formatMatchPercent(data.match_score, "Not analysed")} />
        </dl>
        {data.url && <a className="mt-4 inline-block text-sm font-medium text-blue-700" href={data.url} target="_blank" rel="noreferrer">View source</a>}
      </Panel>
      <Panel title="Actions">
        <div className="flex flex-col gap-3">
          <button className="rounded-md bg-slate-900 px-4 py-2 text-white disabled:bg-slate-400" disabled={!!busy} onClick={() => run(`/ai/analyse/${data.id}`, "analysis")}>{busy === "analysis" ? "Analysing..." : "Analyse"}</button>
          <button className="rounded-md bg-blue-700 px-4 py-2 text-white disabled:bg-blue-300" disabled={!!busy} onClick={() => run(`/ai/generate-bid/${data.id}`, "bid")}>{busy === "bid" ? "Generating..." : "Generate Bid"}</button>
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

function Row({ label, value }: { label: string; value: string }) {
  return <div className="grid grid-cols-[110px_1fr] gap-3"><dt className="text-slate-500">{label}</dt><dd>{value}</dd></div>;
}

function BidsPage() {
  const { data, loading, error, setError } = useResource(() => fetchJson<{ bids: Bid[] }>("/bids"), []);
  const [apiUrl, setApiUrl] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedBid, setSelectedBid] = useState<Bid | null>(null);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "failed">("idle");
  const setBidHeaderCount = useContext(BidCountSetterContext);

  useEffect(() => { apiBaseUrl().then(setApiUrl); }, []);

  const bids = data?.bids || [];
  const activeId = selectedId && bids.some((bid) => bid.id === selectedId) ? selectedId : bids[0]?.id || null;

  useEffect(() => () => setBidHeaderCount?.(null), [setBidHeaderCount]);
  useEffect(() => { setBidHeaderCount?.(bids.length); }, [bids.length, setBidHeaderCount]);

  useEffect(() => {
    if (!activeId) {
      setSelectedBid(null);
      return;
    }
    let active = true;
    setSelectedBid((current) => current?.id === activeId ? current : null);
    fetchJson<Bid>(`/bids/${activeId}`)
      .then((result) => active && setSelectedBid(result))
      .catch((err) => active && setError(err.message || "Unable to load bid detail."))
    return () => {
      active = false;
    };
  }, [activeId, setError]);

  useEffect(() => { setCopyStatus("idle"); }, [activeId]);

  async function copyBidText() {
    const text = selectedBid?.bid_text;
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus("copied");
    } catch (err) {
      setCopyStatus("failed");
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
        <div className="grid gap-6 lg:grid-cols-[0.95fr_1fr]">
          <section>
            <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">Generated Bids</h2>
            <div className="space-y-3">
              {bids.map((bid) => (
                <button
                  key={bid.id}
                  onClick={() => setSelectedId(bid.id)}
                  className={`w-full rounded-lg border bg-white p-4 text-left transition ${
                    activeId === bid.id ? "border-blue-600 shadow-sm" : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="font-semibold">{bid.tender_title || bid.tender_id}</div>
                  <div className="mt-2 flex items-center gap-3 text-sm">
                    <span className="rounded-full border border-yellow-300 bg-yellow-50 px-2 py-0.5 text-yellow-700">{bid.status}</span>
                    <span className="font-semibold text-emerald-600">{formatMatchPercent(bid.match_score, "PDF ready")}</span>
                  </div>
                  <div className="mt-2 text-sm text-slate-500">{formatDateTime(bid.created_at)}</div>
                </button>
              ))}
              {!bids.length && <p className="rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-500">No generated bids yet.</p>}
            </div>
          </section>

          <section className="space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Bid Detail</h2>
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              {selectedSummary ? (
                <>
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <h3 className="text-xl font-bold">{selectedSummary.tender_title || selectedSummary.tender_id}</h3>
                      <p className="mt-3 text-sm text-slate-600">Ref: {selectedRef}</p>
                      <p className="text-sm text-slate-600">Match score: <span className="font-semibold text-emerald-700">{formatMatchPercent(selectedSummary.match_score, "Pending")}</span></p>
                      {rateAndMargin && <p className="text-sm text-slate-600">Rate: {rateAndMargin}</p>}
                      <p className="text-sm text-slate-600">Generated: {formatDateTime(selectedSummary.created_at)}</p>
                    </div>
                    <span className="rounded-full border border-yellow-300 bg-yellow-50 px-3 py-1 text-sm text-yellow-700">{selectedSummary.status}</span>
                  </div>
                  <div className="mt-5 grid gap-3 md:grid-cols-3">
                    <Link className="rounded-md border border-blue-200 px-4 py-3 text-center text-blue-700" to={`/tenders/${selectedSummary.tender_id}`}>View tender →</Link>
                    <button
                      className="rounded-md border border-slate-300 px-4 py-3 text-center disabled:cursor-not-allowed disabled:text-slate-400"
                      disabled={!selectedBid?.bid_text}
                      onClick={copyBidText}
                    >
                      {copyStatus === "copied" ? "Copied" : copyStatus === "failed" ? "Copy failed" : "Copy text"}
                    </button>
                    <a
                      className={`rounded-md px-4 py-3 text-center text-white ${pdfHref ? "bg-blue-600" : "pointer-events-none bg-blue-300"}`}
                      download
                      href={pdfHref}
                    >
                      Download .pdf
                    </a>
                  </div>
                </>
              ) : (
                <p className="text-sm text-slate-500">Select a bid to review.</p>
              )}
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-5">
              <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">Bid Content</h3>
              {detailLoading ? (
                <p className="text-sm text-slate-500">Loading bid content...</p>
              ) : (
                <pre className="max-h-[520px] overflow-auto whitespace-pre-wrap text-sm leading-7 text-slate-800">{selectedBid?.bid_text || "No bid content stored for this draft."}</pre>
              )}
            </div>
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

function ProfilePage() {
  const { data, loading, error, setData, setError } = useResource(() => fetchJson<{ customers: Customer[] }>("/customers"), []);
  const customer = data?.customers?.[0];
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!customer) return;
    const form = new FormData(event.currentTarget);
    setSaving(true);
    try {
      const updated = await fetchJson<Customer>(`/customers/${customer.id}`, {
        method: "PUT",
        body: JSON.stringify({
          name: form.get("name"),
          branche: form.get("branche"),
          region: form.get("region"),
          cpv_codes: String(form.get("cpv_codes") || "").split(",").map((item) => item.trim()).filter(Boolean),
          stundensatz_eur: Number(form.get("stundensatz_eur") || 0),
          marge_prozent: Number(form.get("marge_prozent") || 0),
          min_volume_eur: Number(form.get("min_volume_eur") || 0),
          max_volume_eur: Number(form.get("max_volume_eur") || 0),
          tonalitaet: form.get("tonalitaet"),
        }),
      });
      setData({ customers: [updated] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <Panel title="Profile">Loading...</Panel>;
  if (!customer) return <ErrorPanel message={error || "No customer profile found."} />;
  return (
    <Panel title="Profile">
      <ErrorPanel message={error} />
      <form className="grid gap-4 md:grid-cols-2" onSubmit={submit}>
        {["name", "branche", "region", "stundensatz_eur", "marge_prozent", "min_volume_eur", "max_volume_eur", "tonalitaet"].map((field) => (
          <label key={field} className="grid gap-1 text-sm">
            <span className="font-medium text-slate-600">{field}</span>
            <input name={field} defaultValue={String((customer as unknown as Record<string, unknown>)[field] || "")} className="rounded-md border border-slate-300 px-3 py-2" />
          </label>
        ))}
        <label className="grid gap-1 text-sm md:col-span-2">
          <span className="font-medium text-slate-600">cpv_codes</span>
          <input name="cpv_codes" defaultValue={customer.cpv_codes.join(", ")} className="rounded-md border border-slate-300 px-3 py-2" />
        </label>
        <button className="rounded-md bg-slate-900 px-4 py-2 text-white disabled:bg-slate-400" disabled={saving}>{saving ? "Saving..." : "Save"}</button>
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
  const { isLoaded, isSignedIn } = useUser();
  if (!isLoaded) return <LoadingView />;
  if (!isSignedIn) return <SignInView />;
  return <BrowserRouter><Shell /></BrowserRouter>;
}
