import React, { useState } from 'react';
import { Settings as SettingsIcon, KeyRound, CheckCircle2, AlertCircle } from 'lucide-react';
import legalApi from '../services/api';

// V4 Settings page (from Deepak's V3): free Gemini key, browser only.
// The key is stored in localStorage ONLY — never sent to the server to store,
// never written into code. Sent per-request with each question.
export default function SettingsPage({ health }) {
  const [key, setKey] = useState(() => localStorage.getItem('nyaya_gemini_key') || '');
  const [aiMode, setAiMode] = useState(() => localStorage.getItem('nyaya_ai_mode') || 'auto');
  const [msg, setMsg] = useState(null);
  const [testing, setTesting] = useState(false);

  const save = () => {
    localStorage.setItem('nyaya_gemini_key', key.trim());
    localStorage.setItem('nyaya_ai_mode', aiMode);
    setMsg({ ok: true, text: 'Saved in this browser only.' });
  };
  const test = async () => {
    setTesting(true); setMsg(null);
    try {
      const r = await legalApi.testGeminiKey(key.trim());
      setMsg({ ok: r.ok, text: r.message });
    } catch (e) { setMsg({ ok: false, text: 'Could not reach the backend.' }); }
    finally { setTesting(false); }
  };
  const remove = () => {
    localStorage.removeItem('nyaya_gemini_key'); setKey(''); setMsg({ ok: true, text: 'Key removed from this browser.' });
  };
  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-950"><KeyRound className="h-4 w-4 text-amber-500" />Gemini API key (free)</h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">
            Get a free key in 2 minutes: Google AI Studio (aistudio.google.com) → Get API key → Create API key → paste it here.
            Without a key, answers use the template (still correct and cited). With a key, Gemini writes short bullet-point answers.
            Models tried in order: gemini-3.8-flash → gemini-3.5-flash-lite → gemini-3.5-flash. No Ollama in V4.
          </p>
          <input value={key} onChange={(e) => setKey(e.target.value)} type="password" placeholder="AIza…" className="mt-3 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
          <div className="mt-3 flex flex-wrap gap-2">
            <button onClick={save} className="rounded-lg bg-emerald-950 px-4 py-2 text-sm font-medium text-white">Save key</button>
            <button onClick={test} disabled={testing} className="rounded-lg bg-amber-500 px-4 py-2 text-sm font-medium text-white">{testing ? 'Testing…' : 'Test key'}</button>
            <button onClick={remove} className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600">Remove key</button>
          </div>
          {msg && <p className={`mt-3 flex items-center gap-1.5 text-sm ${msg.ok ? 'text-emerald-700' : 'text-rose-700'}`}>{msg.ok ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}{msg.text}</p>}
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-950"><SettingsIcon className="h-4 w-4 text-amber-500" />Answer style</h3>
          <p className="mt-1 text-xs text-slate-500">V4 default (fixed): <strong>short bullet points, 2–4 points max, each 1 line</strong>, plus the cited section. Unknown / silly questions get only “I don’t know” — no sections shown.</p>
          <label className="mt-3 block text-xs font-semibold text-slate-700">AI mode</label>
          <select value={aiMode} onChange={(e) => setAiMode(e.target.value)} className="mt-1 rounded-lg border border-slate-200 px-2.5 py-2 text-sm">
            <option value="auto">Auto — Gemini if key present, else template</option>
            <option value="gemini">Gemini only</option>
            <option value="template">Template only</option>
          </select>
          <button onClick={save} className="mt-3 rounded-lg bg-emerald-950 px-4 py-2 text-sm font-medium text-white">Save mode</button>
          {health && <p className="mt-3 text-xs text-slate-500">Backend: corpus {health.corpus_size} sections · dense {String(health.dense_available)} · FAISS {String(health.faiss_available)} · model {health.abstractive_model}</p>}
        </div>
      </div>
    </div>
  );
}
