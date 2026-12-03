import React, { useState } from 'react';
import { BarChart3, Loader2 } from 'lucide-react';
import legalApi from '../services/api';

// V4 Graphs page (from Deepak's V3): retrieval scores + ROUGE comparison.
// Plain HTML bars — no chart library needed, works offline.
function Bar({ label, value, max = 1 }) {
  const pct = Math.max(2, Math.round((value / max) * 100));
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-28 shrink-0 truncate font-medium text-slate-700">{label}</span>
      <div className="h-4 flex-1 rounded bg-stone-100"><div className="h-4 rounded bg-amber-500" style={{ width: `${pct}%` }} /></div>
      <span className="w-12 text-right text-slate-500">{Number(value).toFixed(3)}</span>
    </div>
  );
}

export default function GraphsPage() {
  const [q, setQ] = useState('What is the punishment for theft?');
  const [methods, setMethods] = useState(null);
  const [live, setLive] = useState(null);
  const [loading, setLoading] = useState(false);
  const run = async () => {
    setLoading(true);
    try {
      setMethods(await legalApi.getMethods(q));
      setLive(await legalApi.getLiveEvaluation());
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };
  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-950"><BarChart3 className="h-4 w-4 text-amber-500" />Retrieval scores — top 5 hybrid</h3>
          <div className="mt-3 flex gap-2">
            <input value={q} onChange={(e) => setQ(e.target.value)} className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm" placeholder="Ask a question…" />
            <button onClick={run} className="rounded-lg bg-emerald-950 px-4 py-2 text-sm font-medium text-white">{loading ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Run'}</button>
          </div>
          {methods?.hybrid && <div className="mt-4 space-y-2">{methods.hybrid.map((h) => <Bar key={h.id} label={h.id} value={h.score} />)}</div>}
          {methods && <p className="mt-3 text-xs text-slate-500">Dense available: {String(methods.dense_available)} · FAISS: {String(methods.faiss_available)}</p>}
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-emerald-950">Live retrieval check (friend's dataset, V4 corpus)</h3>
          {live ? <p className="mt-2 text-sm text-slate-700">Checked {live.checked} queries — Top-1 accuracy <strong>{live.top1_accuracy}</strong> · Top-5 accuracy <strong>{live.top5_accuracy}</strong></p>
            : <p className="mt-2 text-xs text-slate-500">Press Run above to compute the live check.</p>}
          <p className="mt-2 text-xs text-slate-500">ROUGE comparison lives on the Summarizer page (TextRank vs T5/BART, per judgment).</p>
        </div>
      </div>
    </div>
  );
}
