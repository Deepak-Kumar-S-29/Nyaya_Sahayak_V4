import React, { useState } from 'react';
import {
  User,
  Scale,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Check,
  AlertTriangle,
  ShieldAlert,
  BookOpen,
  Layers,
  ExternalLink,
  Volume2,
} from 'lucide-react';

const CONFIDENCE_STYLES = {
  high: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  medium: 'bg-amber-50 text-emerald-800 border-amber-200',
  low: 'bg-amber-50 text-amber-800 border-amber-200',
  refused: 'bg-rose-50 text-rose-700 border-rose-200',
};

function CitationCard({ citation, onOpenSection }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm transition hover:border-amber-400">
      <div className="flex flex-wrap items-start justify-between gap-2 px-4 py-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-950 px-2 py-0.5 text-[11px] font-semibold text-white">
              Section {citation.section_number}
            </span>
            <span className="text-xs font-semibold text-emerald-800">{citation.act_name}</span>
            {citation.verified && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-3 w-3" /> Verified
              </span>
            )}
          </div>
          <p className="mt-1 text-sm font-semibold text-slate-900">{citation.section_heading}</p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {citation.chapter ? `${citation.chapter} · ` : ''}
            {citation.effective_date ? `Effective ${citation.effective_date} · ` : ''}
            Source: {citation.source || 'Gazette of India / India Code'}
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-stone-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <BookOpen className="h-3.5 w-3.5 text-amber-600" />
            {expanded ? 'Hide Legal Text' : 'Original Text'}
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
          <button
            onClick={() => onOpenSection(citation.source_id)}
            className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-100 hover:text-emerald-950"
            title="Inspect full statutory section"
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {expanded && (
        <div className="border-t border-slate-100 bg-stone-50/90 px-4 py-3">
          <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Verbatim Statutory Provision ({citation.source_id})
          </p>
          <div className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3.5 font-serif text-xs leading-6 text-slate-800">
            {citation.original_text}
          </div>
        </div>
      )}
    </div>
  );
}

export default function ChatMessage({ message, onOpenSection }) {
  const [copied, setCopied] = useState(false);
  const [showSources, setShowSources] = useState(false);

  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="flex max-w-2xl items-start gap-3">
          <div className="rounded-2xl rounded-tr-sm bg-emerald-950 px-4 py-3 text-sm leading-relaxed text-white shadow-sm">
            {message.content}
          </div>
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
            <User className="h-4 w-4" />
          </div>
        </div>
      </div>
    );
  }

  const meta = message.metadata || {};
  const citations = meta.citations || [];
  const sources = meta.sources || [];
  const dateInfo = meta.date_applicability || {};
  const confidence = meta.confidence || 'medium';
  const disclaimer =
    meta.disclaimer ||
    'Nyaya Sahayak provides general legal information for educational purposes only. It does not provide legal advice, replace a qualified advocate or establish an advocate-client relationship.';

  const handleCopy = () => {
    const citesText = citations
      .map((c) => `- ${c.act_name}, Section ${c.section_number}: ${c.section_heading}`)
      .join('\n');
    const full = `${message.content}\n\n${citesText ? `Verified Citations:\n${citesText}\n\n` : ''}Disclaimer: ${disclaimer}`;
    navigator.clipboard.writeText(full);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="flex items-start gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-amber-500 text-white shadow-sm">
        <Scale className="h-4 w-4" />
      </div>

      <div className="min-w-0 flex-1 space-y-3 rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
        {/* Top Meta Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-emerald-950">Nyaya Sahayak</span>
            <span
              className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${
                CONFIDENCE_STYLES[confidence] || CONFIDENCE_STYLES.medium
              }`}
            >
              {meta.refused ? 'Safely Refused' : `${confidence} Confidence`}
            </span>
            {typeof meta.relevance_score === 'number' && !meta.refused && (
              <span className="text-[11px] text-slate-500">
                Relevance: {(meta.relevance_score * 100).toFixed(0)}%
              </span>
            )}
            {meta.retrieval_method && (
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-600">
                {meta.retrieval_method}
              </span>
            )}
          </div>

          <button
            onClick={() => {
              try {
                const u = new SpeechSynthesisUtterance(message.content);
                u.lang = message.language === 'kn' ? 'kn-IN' : 'en-IN';
                window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
              } catch (_) {}
            }}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-stone-50 hover:text-emerald-950"
            title="Listen to this answer"
          >
            <Volume2 className="h-3.5 w-3.5" /> Listen
          </button>
          <button
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-stone-50 hover:text-emerald-950"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy Answer'}
          </button>
        </div>

        {/* Historical / Transitional Date Applicability Banner */}
        {dateInfo.requires_historical_caution && dateInfo.warnings?.length > 0 && (
          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <p className="font-semibold text-amber-900">Historical / Transitional Law Applicability Notice</p>
              <p className="mt-0.5">{dateInfo.warnings[0]}</p>
            </div>
          </div>
        )}

        {/* Plain-Language Explanation */}
        <div className="whitespace-pre-wrap text-sm leading-7 text-slate-800">{message.content}</div>

        {/* Verified Legal Citations */}
        {citations.length > 0 && (
          <div className="space-y-2 pt-1">
            <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-800">
              Verified Legal Citations ({citations.length})
            </h4>
            <div className="space-y-2">
              {citations.map((cite) => (
                <CitationCard
                  key={cite.source_id}
                  citation={cite}
                  onOpenSection={onOpenSection}
                />
              ))}
            </div>
          </div>
        )}

        {/* Expandable Retrieval Sources Inspector */}
        {sources.length > 0 && (
          <div className="pt-1">
            <button
              onClick={() => setShowSources((prev) => !prev)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-800 hover:underline"
            >
              <Layers className="h-3.5 w-3.5" />
              {showSources ? 'Hide' : 'Inspect'} Retrieved Sources & Ranking Signals ({sources.length})
              {showSources ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>

            {showSources && (
              <div className="mt-2 space-y-1.5 rounded-xl border border-slate-200 bg-stone-50 p-3">
                {sources.map((src) => (
                  <div
                    key={src.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 text-xs ring-1 ring-slate-200/80"
                  >
                    <button
                      onClick={() => onOpenSection(src.id)}
                      className="text-left font-medium text-emerald-950 hover:text-amber-600 hover:underline"
                    >
                      #{src.rank} · {src.act_name} — Sec. {src.section_number}: {src.section_heading}
                    </button>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      <span>Score: {Number(src.score).toFixed(3)}</span>
                      {src.signals && (
                        <>
                          <span>Dense: {src.signals.dense_cosine}</span>
                          <span>BM25: {src.signals.bm25_raw}</span>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Mandatory Legal Disclaimer */}
        <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-stone-50 px-3.5 py-2.5 text-[11px] leading-relaxed text-slate-600">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-emerald-800" />
          <p>
            <strong className="text-emerald-950">Disclaimer:</strong> {disclaimer}
          </p>
        </div>
      </div>
    </div>
  );
}
