import React, { useState } from 'react';
import { Search, Loader2, ExternalLink, Layers } from 'lucide-react';
import legalApi from '../services/api';

const METHODS = [
  { id: 'boolean', label: 'Boolean', desc: 'AND / OR / NOT / "exact phrase"' },
  { id: 'tfidf', label: 'TF-IDF', desc: 'Scikit-learn cosine similarity' },
  { id: 'bm25', label: 'BM25', desc: 'rank-bm25 Okapi lexical' },
  { id: 'dense', label: 'Dense FAISS', desc: 'all-MiniLM-L6-v2 semantic' },
  { id: 'hybrid', label: 'Hybrid RRF', desc: 'BM25 + Dense + Exact Sec + Rerank' },
];

const SAMPLE_QUERIES = [
  'punishment for theft under BNS',
  '"culpable homicide" AND NOT accident',
  'anticipatory bail when apprehending arrest',
  'consumer complaint defective goods District Commission',
  'Section 173 BNSS electronic FIR',
];

export default function RetrievalLabPage({ onOpenSection }) {
  const [query, setQuery] = useState('punishment for theft under BNS');
  const [topK, setTopK] = useState(5);
  const [actFilter, setActFilter] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const runComparison = async (qOverride) => {
    const q = (qOverride ?? query).trim();
    if (!q) return;
    setLoading(true);
    setError(null);
    try {
      const res = await legalApi.retrieveSections({
        query: q,
        method: 'hybrid',
        topK,
        actFilter: actFilter || null,
        compareAll: true,
      });
      setData(res);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Retrieval request failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-5">
        {/* Search Controls */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-emerald-950">
            Side-by-Side 5-Method Information Retrieval Comparison
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Test natural-language legal queries, exact section references, or explicit Boolean syntax (
            <code className="rounded bg-slate-100 px-1 py-0.5 text-emerald-950">murder AND punishment NOT abetment</code>,{' '}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-emerald-950">&quot;culpable homicide&quot;</code>).
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              runComparison();
            }}
            className="mt-4 flex flex-wrap items-center gap-3"
          >
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter a legal search query..."
              className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-stone-50 px-4 py-2.5 text-sm focus:border-amber-500 focus:bg-white focus:outline-none"
            />
            <select
              value={actFilter}
              onChange={(e) => setActFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-medium text-slate-700"
            >
              <option value="">All Acts</option>
              <option value="BNS_2023">BNS 2023</option>
              <option value="BNSS_2023">BNSS 2023</option>
              <option value="CPA_2019">CPA 2019</option>
            </select>
            <select
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-medium text-slate-700"
            >
              <option value={3}>Top 3</option>
              <option value={5}>Top 5</option>
              <option value={10}>Top 10</option>
            </select>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-950 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-950 disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Compare All 5
            </button>
          </form>

          <div className="mt-3 flex flex-wrap gap-1.5">
            {SAMPLE_QUERIES.map((sq, idx) => (
              <button
                key={idx}
                onClick={() => {
                  setQuery(sq);
                  runComparison(sq);
                }}
                className="rounded-full border border-slate-200 bg-stone-50 px-3 py-1 text-[11px] font-medium text-slate-700 hover:border-amber-400 hover:bg-amber-50"
              >
                {sq}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">{error}</div>
        )}

        {/* 5-Column Comparison Grid */}
        {data?.comparison && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
            {METHODS.map((m) => {
              const list = data.comparison[m.id] || [];
              const isHybrid = m.id === 'hybrid';
              return (
                <div
                  key={m.id}
                  className={`flex flex-col rounded-2xl border bg-white shadow-sm ${
                    isHybrid ? 'border-amber-400 ring-2 ring-amber-200' : 'border-slate-200'
                  }`}
                >
                  <div
                    className={`rounded-t-2xl border-b px-4 py-3 ${
                      isHybrid ? 'bg-emerald-950 text-white' : 'bg-stone-50 text-emerald-950'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-bold">{m.label}</span>
                      <Layers className="h-4 w-4 opacity-70" />
                    </div>
                    <p className={`mt-0.5 text-[11px] ${isHybrid ? 'text-amber-200' : 'text-slate-500'}`}>
                      {m.desc}
                    </p>
                  </div>

                  <div className="flex-1 space-y-2.5 p-3">
                    {list.length === 0 ? (
                      <p className="py-6 text-center text-xs text-slate-400">No matches returned.</p>
                    ) : (
                      list.map((item) => (
                        <button
                          key={item.id}
                          onClick={() => onOpenSection(item.id)}
                          className="w-full rounded-xl border border-slate-200 bg-stone-50/70 p-3 text-left transition hover:border-amber-400 hover:bg-amber-50/40"
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="rounded bg-emerald-950 px-1.5 py-0.5 text-[10px] font-bold text-white">
                              #{item.rank} · {item.act_id.split('_')[0]} {item.section_number}
                            </span>
                            <span className="text-[11px] font-semibold text-emerald-800">
                              {Number(item.score).toFixed(3)}
                            </span>
                          </div>
                          <p className="mt-1.5 line-clamp-2 text-xs font-semibold text-slate-900">
                            {item.section_heading}
                          </p>
                          <p className="mt-1 line-clamp-2 text-[11px] text-slate-500">
                            {item.original_text}
                          </p>
                          <div className="mt-1.5 flex items-center justify-end text-[10px] font-medium text-amber-600">
                            Inspect <ExternalLink className="ml-0.5 h-3 w-3" />
                          </div>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
