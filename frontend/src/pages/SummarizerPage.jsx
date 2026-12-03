import React, { useState, useEffect } from 'react';
import { FileText, Sparkles, Loader2, ShieldAlert, CheckCircle2, Scale } from 'lucide-react';
import legalApi from '../services/api';

const ROLE_LABELS = {
  facts: { label: 'Material Facts', color: 'border-amber-200 bg-amber-50/70 text-emerald-950' },
  issues: { label: 'Legal Issues', color: 'border-indigo-200 bg-indigo-50/70 text-indigo-900' },
  reasoning: { label: 'Court Reasoning', color: 'border-slate-200 bg-stone-50 text-slate-900' },
  final_decision: { label: 'Final Decision / Order', color: 'border-emerald-200 bg-emerald-50/70 text-emerald-900' },
};

function StructuredSectionList({ sections }) {
  if (!sections) return null;
  const keys = ['facts', 'issues', 'reasoning', 'final_decision'].filter(
    (k) => Array.isArray(sections[k]) && sections[k].length > 0
  );
  if (keys.length === 0) return null;

  return (
    <div className="mt-4 space-y-2.5">
      {keys.map((k) => {
        const cfg = ROLE_LABELS[k];
        return (
          <div key={k} className={`rounded-xl border p-3 ${cfg.color}`}>
            <p className="text-[11px] font-bold uppercase tracking-wider">{cfg.label}</p>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-6">
              {sections[k].map((s, idx) => (
                <li key={idx}>{s}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

export default function SummarizerPage() {
  const [judgments, setJudgments] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [customText, setCustomText] = useState('');
  const [title, setTitle] = useState('');
  const [abstractiveModel, setAbstractiveModel] = useState('t5');
  const [numSentences, setNumSentences] = useState(7);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    legalApi
      .listJudgments()
      .then((list) => {
        setJudgments(list);
        if (list.length > 1) setSelectedId(list[1].id);
        else if (list.length > 0) setSelectedId(list[0].id);
      })
      .catch(console.error);
  }, []);

  const handleLoadSample = async (jid) => {
    setSelectedId(jid);
    if (!jid) return;
    try {
      const detail = await legalApi.getJudgmentById(jid);
      setTitle(detail.title || jid);
      setCustomText(detail.judgment_text || '');
    } catch (err) {
      console.error(err);
    }
  };

  const handleSummarize = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const payload =
        customText.trim().length > 0
          ? {
              judgmentText: customText,
              judgmentId: selectedId || null,
              title: title || 'Submitted Court Judgment',
              numSentences,
              abstractiveModel,
            }
          : {
              judgmentId: selectedId,
              numSentences,
              abstractiveModel,
            };
      const res = await legalApi.summarizeJudgment(payload);
      setResult(res);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Summarisation failed. Check backend logs.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Input Form */}
        <form onSubmit={handleSummarize} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-emerald-950">
                Indian Court Judgment Summariser (Extractive TextRank vs Abstractive T5 / BART)
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Select a real Supreme Court judgment from our bundled IN-Abs / ILDC corpus or paste your own judgment text.
              </p>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
            <div className="md:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Bundled Supreme Court Judgments (IN-Abs & ILDC)
              </label>
              <select
                value={selectedId}
                onChange={(e) => handleLoadSample(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-stone-50 px-3 py-2 text-xs text-slate-800 focus:border-amber-500 focus:bg-white focus:outline-none"
              >
                <option value="">-- Paste Custom Judgment Below --</option>
                {judgments.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.id} ({j.word_count} words) — {j.title}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Abstractive Model</label>
                <select
                  value={abstractiveModel}
                  onChange={(e) => setAbstractiveModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-800"
                >
                  <option value="t5">FLAN-T5 Base</option>
                  <option value="bart">BART Large CNN</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">TextRank Sentences</label>
                <input
                  type="number"
                  min={3}
                  max={15}
                  value={numSentences}
                  onChange={(e) => setNumSentences(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-800"
                />
              </div>
            </div>
          </div>

          <div className="mt-3">
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Judgment Text (optional if bundled judgment selected)
            </label>
            <textarea
              rows={5}
              value={customText}
              onChange={(e) => setCustomText(e.target.value)}
              placeholder="Paste court judgment text here (or click 'Generate Both Summaries' to summarize the selected Supreme Court judgment)..."
              className="w-full rounded-xl border border-slate-300 bg-stone-50 p-3 font-serif text-xs leading-relaxed text-slate-800 focus:border-amber-500 focus:bg-white focus:outline-none"
            />
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-[11px] text-slate-500">
              Long judgments are automatically split along sentence boundaries for abstractive chunking.
            </p>
            <button
              type="submit"
              disabled={loading || (!selectedId && customText.trim().split(/\s+/).length < 30)}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-950 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-950 disabled:opacity-40"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? 'Generating Extractive & Abstractive Summaries...' : 'Generate Both Summaries'}
            </button>
          </div>
        </form>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">{error}</div>
        )}

        {/* Side-by-Side Summaries + ROUGE Metrics */}
        {result && (
          <div className="space-y-5">
            {/* ROUGE & Grounding Score Bar */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {result.rouge_comparison && (
                <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-800">
                    ROUGE Comparison vs Human Reference Summary
                  </h4>
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-1.5">Method</th>
                          <th className="py-1.5">ROUGE-1 (F1)</th>
                          <th className="py-1.5">ROUGE-2 (F1)</th>
                          <th className="py-1.5">ROUGE-L (F1)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 font-medium">
                        <tr>
                          <td className="py-2 text-emerald-950">Extractive (TextRank)</td>
                          <td className="py-2">{result.rouge_comparison.textrank.rouge1.f1}</td>
                          <td className="py-2">{result.rouge_comparison.textrank.rouge2.f1}</td>
                          <td className="py-2">{result.rouge_comparison.textrank.rougeL.f1}</td>
                        </tr>
                        <tr>
                          <td className="py-2 text-emerald-800">Abstractive ({abstractiveModel.toUpperCase()})</td>
                          <td className="py-2">{result.rouge_comparison.abstractive.rouge1.f1}</td>
                          <td className="py-2">{result.rouge_comparison.abstractive.rouge2.f1}</td>
                          <td className="py-2">{result.rouge_comparison.abstractive.rougeL.f1}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-800">
                  Factual Grounding & Compression Diagnostics
                </h4>
                <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-stone-50 p-3">
                    <p className="font-semibold text-emerald-950">TextRank (Extractive)</p>
                    <p className="mt-1 text-slate-600">
                      Source Grounding: <strong>{(result.grounding_comparison.textrank.lexical_source_grounding * 100).toFixed(1)}%</strong>
                    </p>
                    <p className="text-slate-600">
                      Words: {result.extractive.word_count} / {result.original_word_count} ({(result.extractive.compression_ratio * 100).toFixed(1)}%)
                    </p>
                  </div>
                  <div className="rounded-xl bg-amber-50/50 p-3">
                    <p className="font-semibold text-emerald-950">Abstractive ({result.abstractive.model_name})</p>
                    <p className="mt-1 text-slate-600">
                      Source Grounding: <strong>{(result.grounding_comparison.abstractive.lexical_source_grounding * 100).toFixed(1)}%</strong>
                    </p>
                    <p className="text-slate-600">
                      Words: {result.abstractive.word_count} / {result.original_word_count} ({result.abstractive.chunks_processed} chunks)
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Dual Summary Columns */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              {/* Extractive TextRank */}
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <FileText className="h-5 w-5 text-emerald-800" />
                    <div>
                      <h4 className="text-sm font-bold text-emerald-950">Extractive Summary — TextRank</h4>
                      <p className="text-[11px] text-slate-500">
                        100% verbatim sentences ranked via TF-IDF Cosine Graph + PageRank
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3 w-3" /> Verbatim
                  </span>
                </div>
                <p className="mt-4 whitespace-pre-wrap font-serif text-xs leading-7 text-slate-800">
                  {result.extractive.summary}
                </p>
                <StructuredSectionList sections={result.extractive.structured_sections} />
              </div>

              {/* Abstractive T5 / BART */}
              <div className="rounded-2xl border border-amber-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <Scale className="h-5 w-5 text-amber-600" />
                    <div>
                      <h4 className="text-sm font-bold text-emerald-950">
                        Abstractive Summary — {result.abstractive.model_name}
                      </h4>
                      <p className="text-[11px] text-slate-500">
                        Beam-search Seq2Seq synthesis with sentence-boundary chunking
                      </p>
                    </div>
                  </div>
                  <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                    Abstractive
                  </span>
                </div>
                <p className="mt-4 whitespace-pre-wrap text-sm leading-7 text-slate-800">
                  {result.abstractive.summary}
                </p>
                <StructuredSectionList sections={result.abstractive.structured_sections} />
              </div>
            </div>

            <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-emerald-800" />
              <span>{result.disclaimer}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
