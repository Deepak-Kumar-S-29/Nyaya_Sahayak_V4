import React, { useState } from 'react';
import { Upload, FileText, Loader2 } from 'lucide-react';
import legalApi from '../services/api';

// V4 Upload page (from Deepak's V3): judgment -> summarise, act -> add sections.
// Max 10 MB per file. Do not upload private documents.
export default function UploadPage() {
  const [judgResult, setJudgResult] = useState(null);
  const [actResult, setActResult] = useState(null);
  const [loading, setLoading] = useState(null);
  const [error, setError] = useState(null);
  const [act, setAct] = useState('OTHER');

  const uploadJudgment = async (e) => {
    const f = e.target.files?.[0]; if (!f) return;
    setLoading('judgment'); setError(null);
    try {
      const fd = new FormData(); fd.append('file', f);
      setJudgResult(await legalApi.uploadJudgment(fd));
    } catch (err) { setError(err?.response?.data?.error || 'Upload failed.'); }
    finally { setLoading(null); }
  };
  const uploadAct = async (e) => {
    const f = e.target.files?.[0]; if (!f) return;
    setLoading('act'); setError(null);
    try {
      const fd = new FormData(); fd.append('file', f); fd.append('act', act);
      setActResult(await legalApi.uploadAct(fd));
    } catch (err) { setError(err?.response?.data?.error || 'Upload failed.'); }
    finally { setLoading(null); }
  };
  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-4xl space-y-6">
        {error && <p className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">{error}</p>}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-950"><FileText className="h-4 w-4 text-amber-500" />Summarise a judgment (PDF / TXT)</h3>
          <p className="mt-1 text-xs text-slate-500">TextRank + T5/BART summaries with ROUGE scores.</p>
          <label className="mt-3 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-emerald-950 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-900">
            <Upload className="h-4 w-4" />{loading === 'judgment' ? 'Summarising…' : 'Choose judgment file'}
            <input type="file" accept=".pdf,.txt" className="hidden" onChange={uploadJudgment} />
          </label>
          {judgResult && <div className="mt-4 space-y-2 text-sm"><p><strong>Extractive:</strong> {judgResult.extractive?.summary}</p><p><strong>Abstractive ({judgResult.abstractive?.model_name}):</strong> {judgResult.abstractive?.summary}</p>{judgResult.rouge_comparison && <p className="text-xs text-slate-500">ROUGE-1: TextRank {judgResult.rouge_comparison.textrank.rouge1.f1} · Abstractive {judgResult.rouge_comparison.abstractive.rouge1.f1}</p>}</div>}
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-950"><Upload className="h-4 w-4 text-amber-500" />Add an act to the corpus (PDF / TXT)</h3>
          <p className="mt-1 text-xs text-slate-500">Sections are parsed from headings like “12. Theft” and become searchable immediately.</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <select value={act} onChange={(e) => setAct(e.target.value)} className="rounded-lg border border-slate-200 px-2.5 py-2 text-sm">
              <option value="OTHER">Other act</option><option value="BNS">BNS</option><option value="BNSS">BNSS</option><option value="CPA">CPA</option>
            </select>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-amber-500 px-4 py-2 text-sm font-medium text-white hover:bg-amber-600">
              {loading === 'act' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}Choose act file
              <input type="file" accept=".pdf,.txt" className="hidden" onChange={uploadAct} />
            </label>
          </div>
          {actResult && <p className="mt-3 text-sm text-emerald-800">{actResult.message}</p>}
        </div>
      </div>
    </div>
  );
}
