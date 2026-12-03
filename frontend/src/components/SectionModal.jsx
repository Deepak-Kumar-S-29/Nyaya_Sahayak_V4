import React, { useState } from 'react';
import { X, Copy, Check, ExternalLink, Calendar, BookOpen } from 'lucide-react';

export default function SectionModal({ section, onClose }) {
  const [copied, setCopied] = useState(false);

  if (!section) return null;

  const handleCopy = () => {
    const text = `${section.act_name} — Section ${section.section_number}: ${section.section_heading}\n\n${section.original_text}`;
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-emerald-950/60 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-emerald-950 px-6 py-4 text-white">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-amber-200">
              <span className="rounded bg-amber-500/20 px-2 py-0.5 font-semibold text-amber-200 ring-1 ring-amber-400/30">
                {section.act_name}
              </span>
              <span>Section {section.section_number}</span>
              {section.effective_date && (
                <span className="flex items-center gap-1">
                  <Calendar className="h-3 w-3" /> Effective {section.effective_date}
                </span>
              )}
            </div>
            <h3 className="mt-1.5 text-lg font-bold">{section.section_heading}</h3>
            {section.chapter && <p className="mt-0.5 text-xs text-slate-300">{section.chapter}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-300 hover:bg-emerald-950 hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Original Statutory Text Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-800">
              <BookOpen className="h-4 w-4" />
              Verbatim Official Statutory Text
            </div>
            <button
              onClick={handleCopy}
              className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-stone-50"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy Text'}
            </button>
          </div>

          <div className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-stone-50 p-5 font-serif text-sm leading-7 text-slate-800">
            {section.original_text}
          </div>

          {/* Metadata Footer Details */}
          <div className="mt-4 grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600 sm:grid-cols-2">
            <div>
              <span className="font-semibold text-slate-800">Section ID:</span> {section.id}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Law Type:</span> {section.law_type || 'Statutory'}
            </div>
            <div className="sm:col-span-2">
              <span className="font-semibold text-slate-800">Official Source:</span> {section.source}
            </div>
            {section.document_version && (
              <div className="sm:col-span-2">
                <span className="font-semibold text-slate-800">Gazette Version:</span> {section.document_version}
              </div>
            )}
            {section.source_url && (
              <div className="sm:col-span-2">
                <a
                  href={section.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-amber-600 hover:underline"
                >
                  View Official Gazette PDF <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
