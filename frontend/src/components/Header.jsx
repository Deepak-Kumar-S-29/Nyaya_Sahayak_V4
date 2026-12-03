import React from 'react';
import { Menu, Globe, Cpu, CheckCircle2, AlertCircle } from 'lucide-react';

const TAB_TITLES = {
  chat: {
    title: 'Nyaya Sahayak Legal Assistant',
    subtitle: 'Verified answers grounded in BNS 2023, BNSS 2023 & Consumer Protection Act 2019',
  },
  acts: {
    title: 'Official Indian Legal Corpus',
    subtitle: 'Browse and inspect all 1001 verified Gazette statutory sections',
  },
  retrieval: {
    title: 'Hybrid Information Retrieval Lab',
    subtitle: 'Compare Boolean, TF-IDF, BM25, FAISS Dense & Hybrid RRF side-by-side',
  },
  summarizer: {
    title: 'Court Judgment Summarisation',
    subtitle: 'Compare Extractive TextRank vs Abstractive FLAN-T5 / BART with ROUGE metrics',
  },
  evaluation: {
    title: 'Academic Evaluation Benchmarks',
    subtitle: 'Real test metrics: Precision@K, Recall@K, MRR, RAG Faithfulness & ROUGE',
  },
  history: { title: 'Saved History', subtitle: 'Every Q&A, newest first — delete one or clear all' },
  upload: { title: 'Upload Files', subtitle: 'Summarise a judgment, or add an act to the corpus' },
  graphs: { title: 'Graphs', subtitle: 'Retrieval scores and ROUGE comparison' },
  settings: { title: 'Settings — Gemini AI', subtitle: 'Free Gemini key (browser only) · AI mode · short bullet answers' },
};

export default function Header({
  activeTab,
  language,
  setLanguage,
  retrievalMethod,
  setRetrievalMethod,
  health,
  onOpenMobile,
}) {
  const meta = TAB_TITLES[activeTab] || TAB_TITLES.chat;
  const llmOk = health?.llm_status?.status === 'ok';

  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 shadow-sm sm:px-6">
      <div className="flex items-center gap-3">
        <button
          onClick={onOpenMobile}
          className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-stone-50 lg:hidden"
          aria-label="Open menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <h2 className="text-base font-bold text-emerald-950 sm:text-lg">{meta.title}</h2>
          <p className="hidden text-xs text-slate-500 sm:block">{meta.subtitle}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {/* Language Selector (English / Kannada / Auto) */}
        {activeTab === 'chat' && (
          <div className="flex items-center rounded-lg border border-slate-200 bg-stone-50 p-0.5 text-xs font-medium">
            <Globe className="mx-1.5 h-3.5 w-3.5 text-slate-400" />
            {[
              { id: 'auto', label: 'Auto' },
              { id: 'en', label: 'English' },
              { id: 'kn', label: 'ಕನ್ನಡ' },
            ].map((opt) => (
              <button
                key={opt.id}
                onClick={() => setLanguage(opt.id)}
                className={`rounded-md px-2.5 py-1 transition ${
                  language === opt.id
                    ? 'bg-emerald-950 text-white shadow-sm'
                    : 'text-slate-600 hover:text-emerald-950'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        )}

        {/* Retrieval Method Selector in Chat */}
        {activeTab === 'chat' && (
          <select
            value={retrievalMethod}
            onChange={(e) => setRetrievalMethod(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-amber-500 focus:outline-none"
            title="Active retrieval strategy"
          >
            <option value="hybrid">Hybrid RRF + Rerank</option>
            <option value="hybrid_weighted">Hybrid Normalized Weighted</option>
            <option value="bm25">BM25 Lexical</option>
            <option value="dense">Dense FAISS (EN)</option>
            <option value="dense_multilingual">Dense FAISS (Multilingual)</option>
            <option value="tfidf">TF-IDF Cosine</option>
            <option value="boolean">Boolean Retrieval</option>
          </select>
        )}

        {/* Backend & Ollama Health Badge */}
        <div
          className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
            health
              ? llmOk
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-amber-200 bg-amber-50 text-amber-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
          title={
            health
              ? `Corpus: ${health.corpus_size} sections | AI: ${health.ai_mode} | FAISS: ${health.faiss_available ? 'on' : 'off'}`
              : 'Connecting to FastAPI backend...'
          }
        >
          {health ? (
            llmOk ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
            ) : (
              <Cpu className="h-3.5 w-3.5 text-amber-600" />
            )
          ) : (
            <AlertCircle className="h-3.5 w-3.5 text-rose-600" />
          )}
          <span className="hidden md:inline">
            {health
              ? `${health.corpus_size} Sections · Gemini ${health.ai_mode}`
              : 'Backend Offline'}
          </span>
        </div>
      </div>
    </header>
  );
}
