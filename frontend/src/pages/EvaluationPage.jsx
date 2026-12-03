import React, { useState, useEffect } from 'react';
import { BarChart3, CheckCircle2, Loader2, RefreshCw } from 'lucide-react';
import legalApi from '../services/api';

export default function EvaluationPage() {
  const [reports, setReports] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadReports = () => {
    setLoading(true);
    legalApi
      .getEvaluationResults()
      .then(setReports)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadReports();
  }, []);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-500">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-amber-600" />
        Loading real evaluation reports...
      </div>
    );
  }

  const ret = reports?.retrieval_evaluation;
  const multi = reports?.multilingual_evaluation;
  const rag = reports?.rag_evaluation;
  const sum = reports?.summarization_evaluation;
  const hasAny = ret || multi || rag || sum;

  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-emerald-950">
              Empirical Evaluation Suite Results (Actual Test Runs)
            </h3>
            <p className="text-xs text-slate-500">
              All metrics below are computed directly from verified test datasets under <code>evaluation/</code>.
            </p>
          </div>
          <button
            onClick={loadReports}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-stone-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>

        {!hasAny && (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
            Evaluation result files have not been generated yet. Run the Phase 10 evaluation runner to populate{' '}
            <code>evaluation/results/</code>.
          </div>
        )}

        {/* 1. Retrieval Benchmark Table */}
        {ret && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-5 w-5 text-emerald-800" />
              <h4 className="text-sm font-bold text-emerald-950">
                1. Five-Method Retrieval Benchmark ({ret.total_queries} Verified Legal Queries)
              </h4>
            </div>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-stone-50 text-slate-600">
                    <th className="px-3 py-2.5">Method</th>
                    <th className="px-3 py-2.5">Precision@1</th>
                    <th className="px-3 py-2.5">Precision@5</th>
                    <th className="px-3 py-2.5">Recall@5</th>
                    <th className="px-3 py-2.5">MRR</th>
                    <th className="px-3 py-2.5">Avg Latency (ms)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(ret.methods || {}).map(([method, m]) => (
                    <tr key={method} className={method === 'hybrid' ? 'bg-amber-50/50 font-semibold' : ''}>
                      <td className="px-3 py-2.5 uppercase text-emerald-950">{method}</td>
                      <td className="px-3 py-2.5">{m['precision@1']}</td>
                      <td className="px-3 py-2.5">{m['precision@5']}</td>
                      <td className="px-3 py-2.5">{m['recall@5']}</td>
                      <td className="px-3 py-2.5 text-emerald-800">{m.mrr}</td>
                      <td className="px-3 py-2.5 text-slate-500">{m.avg_latency_ms}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 2. Multilingual Kannada Retrieval Evaluation */}
        {multi && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h4 className="text-sm font-bold text-emerald-950">
              2. Independent Kannada Multilingual Retrieval Evaluation ({multi.total_queries} Kannada Queries)
            </h4>
            <p className="mt-1 text-xs text-slate-500">
              Demonstrates why a dedicated multilingual embedding model + bilingual hybrid retrieval outperforms English-only dense embeddings on Kannada legal queries.
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-stone-50 text-slate-600">
                    <th className="px-3 py-2.5">Method</th>
                    <th className="px-3 py-2.5">Recall@5</th>
                    <th className="px-3 py-2.5">Precision@5</th>
                    <th className="px-3 py-2.5">MRR</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(multi.methods || {}).map(([method, m]) => (
                    <tr key={method} className={method === 'hybrid' ? 'bg-amber-50/50 font-semibold' : ''}>
                      <td className="px-3 py-2.5 uppercase text-emerald-950">{method}</td>
                      <td className="px-3 py-2.5">{m['recall@5']}</td>
                      <td className="px-3 py-2.5">{m['precision@5']}</td>
                      <td className="px-3 py-2.5 text-emerald-800">{m.mrr}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 3. RAG & Guardrail Evaluation */}
        {rag && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h4 className="text-sm font-bold text-emerald-950">
              3. RAG Faithfulness, Citation Accuracy & Safety Guardrails ({rag.total_cases} Test Cases)
            </h4>
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {[
                { label: 'Citation Correctness', val: rag.summary?.citation_correctness },
                { label: 'Answer Faithfulness', val: rag.summary?.answer_faithfulness },
                { label: 'Context Relevance', val: rag.summary?.context_relevance },
                { label: 'Answer Relevance', val: rag.summary?.answer_relevance },
                { label: 'Unsupported Claim Rate', val: rag.summary?.unsupported_claim_rate },
                { label: 'Refusal Accuracy', val: rag.summary?.refusal_accuracy },
              ].map((kpi) => (
                <div key={kpi.label} className="rounded-xl border border-slate-200 bg-stone-50 p-3">
                  <p className="text-[11px] font-medium text-slate-500">{kpi.label}</p>
                  <p className="mt-1 text-lg font-bold text-emerald-950">
                    {typeof kpi.val === 'number' ? `${(kpi.val * 100).toFixed(1)}%` : '—'}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 4. Summarisation ROUGE Evaluation */}
        {sum && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h4 className="text-sm font-bold text-emerald-950">
              4. Court Judgment Summarisation ROUGE Benchmark ({sum.cases_evaluated} Supreme Court Judgments)
            </h4>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-stone-50 text-slate-600">
                    <th className="px-3 py-2.5">Method</th>
                    <th className="px-3 py-2.5">ROUGE-1 F1</th>
                    <th className="px-3 py-2.5">ROUGE-2 F1</th>
                    <th className="px-3 py-2.5">ROUGE-L F1</th>
                    <th className="px-3 py-2.5">Source Grounding</th>
                    <th className="px-3 py-2.5">Compression</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(sum.summary_metrics || {}).map(([method, m]) => (
                    <tr key={method}>
                      <td className="px-3 py-2.5 font-semibold uppercase text-emerald-950">{method}</td>
                      <td className="px-3 py-2.5">{m.avg_rouge1_f1}</td>
                      <td className="px-3 py-2.5">{m.avg_rouge2_f1}</td>
                      <td className="px-3 py-2.5 text-emerald-800 font-semibold">{m.avg_rougeL_f1}</td>
                      <td className="px-3 py-2.5">
                        <span className="inline-flex items-center gap-1 text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" /> {(m.avg_lexical_grounding * 100).toFixed(1)}%
                        </span>
                      </td>
                      <td className="px-3 py-2.5 text-slate-500">{(m.avg_compression_ratio * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
