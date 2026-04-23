"use client";

import { useEffect, useState } from "react";
import { UserButton } from "@clerk/nextjs";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Tender = {
  id: string;
  title: string;
  status: string;
};

type TenderDetail = {
  id: string;
  external_id: string;
  title: string;
  vergabestelle: string | null;
  status: string;
  url: string;
  created_at: string;
  match_score: number | null;
};

type Analysis = {
  match_score: number;
  summary: string;
  recommendation: string;
  reasoning: string;
};

export default function Home() {
  const [tenders, setTenders] = useState<Tender[]>([]);
  const [selected, setSelected] = useState<TenderDetail | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [analysisLoading, setAnalysisLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/tenders`)
      .then((res) => res.json())
      .then((data) => {
        setTenders(data.tenders);
        setLoading(false);
      });
  }, []);

  const openDetail = (id: string) => {
    setDetailLoading(true);
    setAnalysis(null);
    fetch(`${API}/tenders/${id}`)
      .then((res) => res.json())
      .then((data) => {
        setSelected(data);
        setDetailLoading(false);
      });
  };

  const runAnalysis = () => {
    if (!selected) return;
    setAnalysisLoading(true);
    fetch(`${API}/ai/analyse/${selected.id}`, { method: "POST" })
      .then((res) => res.json())
      .then((data) => {
        setAnalysis(data);
        setAnalysisLoading(false);
        setTenders((prev) =>
          prev.map((t) =>
            t.id === selected.id ? { ...t, status: data.recommendation.toLowerCase() } : t
          )
        );
      });
  };

  const scoreColor = (score: number) => {
    if (score >= 70) return "text-green-600";
    if (score >= 40) return "text-yellow-600";
    return "text-red-500";
  };

  const badgeColor = (rec: string) => {
    if (rec === "PURSUE") return "bg-green-100 text-green-700 border border-green-300";
    if (rec === "CONSIDER") return "bg-yellow-100 text-yellow-700 border border-yellow-300";
    return "bg-red-100 text-red-700 border border-red-300";
  };

  return (
    <div className="min-h-screen bg-gray-50 font-sans">
      <header className="bg-white border-b border-gray-200 px-8 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">AutoBid</h1>
          <p className="text-sm text-gray-500">Public Tender Dashboard</p>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-400">{tenders.length} tenders loaded</span>
          <UserButton afterSignOutUrl="/sign-in" />
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-8 py-8 flex gap-6">
        <div className="w-1/2">
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
            Latest Tenders
          </h2>
          {loading ? (
            <p className="text-gray-400 text-sm">Loading tenders...</p>
          ) : (
            <div className="flex flex-col gap-2">
              {tenders.map((tender) => (
                <button
                  key={tender.id}
                  onClick={() => openDetail(tender.id)}
                  className={`text-left bg-white border rounded-lg px-4 py-3 hover:border-blue-400 hover:shadow-sm transition-all ${
                    selected?.id === tender.id ? "border-blue-500 shadow-sm" : "border-gray-200"
                  }`}
                >
                  <p className="text-sm font-medium text-gray-800 line-clamp-2">{tender.title}</p>
                  <span className="mt-1 inline-block text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full">
                    {tender.status}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="w-1/2 flex flex-col gap-4">
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide">
            Tender Detail
          </h2>
          <div className="bg-white border border-gray-200 rounded-lg p-5">
            {detailLoading ? (
              <p className="text-gray-400 text-sm">Loading detail...</p>
            ) : selected ? (
              <div className="flex flex-col gap-3">
                <h3 className="text-base font-semibold text-gray-900">{selected.title}</h3>
                <div className="flex flex-col gap-1 text-sm text-gray-600">
                  <p><span className="font-medium text-gray-700">ID: </span>{selected.external_id}</p>
                  <p><span className="font-medium text-gray-700">Buyer: </span>{selected.vergabestelle ?? "—"}</p>
                  <p><span className="font-medium text-gray-700">Status: </span>{selected.status}</p>
                  <p><span className="font-medium text-gray-700">Created: </span>{new Date(selected.created_at).toLocaleDateString()}</p>
                </div>
                {selected.url && (
                  <a href={selected.url} target="_blank" rel="noopener noreferrer" className="text-sm text-blue-600 hover:underline">
                    View on TED →
                  </a>
                )}
                <button
                  onClick={runAnalysis}
                  disabled={analysisLoading}
                  className="mt-2 w-full py-2 px-4 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white text-sm font-medium rounded-lg transition-colors"
                >
                  {analysisLoading ? "Analysing with Claude AI..." : "Analyse with Claude AI"}
                </button>
              </div>
            ) : (
              <p className="text-gray-400 text-sm">Select a tender to see details.</p>
            )}
          </div>

          {analysis && (
            <div className="bg-white border border-gray-200 rounded-lg p-5">
              <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
                AI Analysis
              </h3>
              <div className="flex items-center gap-3 mb-3">
                <span className={`text-3xl font-bold ${scoreColor(analysis.match_score)}`}>
                  {analysis.match_score}
                </span>
                <span className="text-gray-400 text-sm">/ 100</span>
                <span className={`ml-auto px-3 py-1 rounded-full text-sm font-semibold ${badgeColor(analysis.recommendation)}`}>
                  {analysis.recommendation}
                </span>
              </div>
              <p className="text-sm text-gray-700 mb-2">{analysis.summary}</p>
              <p className="text-xs text-gray-500 italic">{analysis.reasoning}</p>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}