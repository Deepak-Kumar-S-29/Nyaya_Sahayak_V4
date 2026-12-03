import React, { useState, useEffect } from 'react';
import { Trash2, Loader2, History as HistoryIcon } from 'lucide-react';
import legalApi from '../services/api';

// V4 History page (from Deepak's V3): saved Q&A, per-entry delete + clear-all.
// Refused entries show ONLY "I don't know" — no citations, by design.
export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const load = () => {
    setLoading(true);
    legalApi.getHistory().then(setItems).catch(console.error).finally(() => setLoading(false));
  };
  useEffect(load, []);
  const delOne = async (id) => { await legalApi.deleteHistoryEntry(id); load(); };
  const clearAll = async () => {
    if (!window.confirm('Clear all history?')) return;
    await legalApi.clearHistory(); load();
  };
  if (loading) return <div className="flex h-full items-center justify-center text-sm text-slate-500"><Loader2 className="mr-2 h-5 w-5 animate-spin text-amber-500" />Loading history…</div>;
  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-4xl space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-base font-bold text-emerald-950"><HistoryIcon className="h-5 w-5 text-amber-500" />History ({items.length})</h3>
          {items.length > 0 && <button onClick={clearAll} className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700">Clear all</button>}
        </div>
        {items.length === 0 && <p className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">No history yet — ask a question in Chat first.</p>}
        {items.map((e) => (
          <div key={e.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-emerald-950">{e.question}</p>
                <p className="mt-1 whitespace-pre-line text-sm text-slate-700">{e.answer}</p>
                <p className="mt-1 text-[11px] text-slate-400">{e.timestamp} · AI: {e.ai_mode} · {e.language === 'kn' ? 'ಕನ್ನಡ' : 'English'}{e.citations?.length ? ` · Cited: ${e.citations.join(', ')}` : ''}</p>
              </div>
              <button onClick={() => delOne(e.id)} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" title="Delete this entry"><Trash2 className="h-4 w-4" /></button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
