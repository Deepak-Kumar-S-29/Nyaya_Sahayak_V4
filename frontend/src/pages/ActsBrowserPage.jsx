import React, { useState, useEffect } from 'react';
import { BookOpen, Search, Calendar, ChevronRight, Loader2, ExternalLink } from 'lucide-react';
import legalApi from '../services/api';

export default function ActsBrowserPage({ onOpenSection }) {
  const [acts, setActs] = useState([]);
  const [selectedAct, setSelectedAct] = useState('BNS_2023');
  const [sections, setSections] = useState([]);
  const [total, setTotal] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);

  const LIMIT = 40;

  useEffect(() => {
    legalApi.listActs().then(setActs).catch(console.error);
  }, []);

  useEffect(() => {
    setLoading(true);
    legalApi
      .listActSections(selectedAct, { search: searchTerm, offset, limit: LIMIT })
      .then((res) => {
        setSections(res.sections || []);
        setTotal(res.total || 0);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [selectedAct, searchTerm, offset]);

  const activeActMeta = acts.find((a) => a.act_id === selectedAct);

  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Act Selector Cards */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {acts.map((act) => {
            const active = act.act_id === selectedAct;
            return (
              <button
                key={act.act_id}
                onClick={() => {
                  setSelectedAct(act.act_id);
                  setOffset(0);
                  setSearchTerm('');
                }}
                className={`rounded-2xl border p-4 text-left transition ${
                  active
                    ? 'border-emerald-900 bg-emerald-950 text-white shadow-md'
                    : 'border-slate-200 bg-white text-slate-800 hover:border-amber-400 hover:shadow-sm'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span
                    className={`rounded-md px-2 py-0.5 text-xs font-bold ${
                      active ? 'bg-amber-500/30 text-amber-200' : 'bg-emerald-50 text-emerald-950'
                    }`}
                  >
                    {act.short_name} · {act.act_number}
                  </span>
                  <span className={`text-xs font-semibold ${active ? 'text-amber-200' : 'text-amber-600'}`}>
                    {act.section_count} Sections
                  </span>
                </div>
                <h3 className="mt-2 text-sm font-bold">{act.act_name}</h3>
                <div className={`mt-2 flex items-center gap-3 text-[11px] ${active ? 'text-slate-300' : 'text-slate-500'}`}>
                  <span className="flex items-center gap-1">
                    <Calendar className="h-3 w-3" /> Effective {act.effective_date}
                  </span>
                  <span>{act.chapter_count} Chapters</span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Active Act Notice */}
        {activeActMeta && (
          <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 text-xs leading-relaxed text-emerald-950">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">
                {activeActMeta.act_name} ({activeActMeta.law_type.replace(/_/g, ' ')}) — Replaces {activeActMeta.replaces}
              </p>
              <a
                href={activeActMeta.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-medium text-emerald-800 hover:underline"
              >
                Gazette PDF <ExternalLink className="h-3 w-3" />
              </a>
            </div>
            <p className="mt-1 text-slate-700">{activeActMeta.effective_date_notes}</p>
          </div>
        )}

        {/* Section Filter & Table */}
        <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-4">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setOffset(0);
                }}
                placeholder="Search by section number (e.g., 103, 173, 35) or keyword (e.g., murder, bail, consumer)..."
                className="w-full rounded-lg border border-slate-300 bg-stone-50 py-2 pl-9 pr-4 text-sm focus:border-amber-500 focus:bg-white focus:outline-none"
              />
            </div>
            <span className="text-xs font-medium text-slate-500">
              Showing {sections.length} of {total} sections
            </span>
          </div>

          {loading ? (
            <div className="flex items-center justify-center py-12 text-slate-500">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-amber-600" />
              Loading statutory sections...
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {sections.map((sec) => (
                <button
                  key={sec.id}
                  onClick={() => onOpenSection(sec.id)}
                  className="flex w-full items-center justify-between gap-4 px-4 py-3 text-left transition hover:bg-amber-50/40"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2.5">
                      <span className="w-20 shrink-0 rounded bg-emerald-50 px-2 py-0.5 text-center text-xs font-bold text-emerald-950">
                        Sec. {sec.section_number}
                      </span>
                      <span className="truncate text-sm font-semibold text-slate-900">
                        {sec.section_heading}
                      </span>
                    </div>
                    <p className="mt-1 truncate pl-[90px] text-[11px] text-slate-500">{sec.chapter}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1 text-xs font-medium text-amber-600">
                    <BookOpen className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">View Text</span>
                    <ChevronRight className="h-4 w-4" />
                  </div>
                </button>
              ))}
            </div>
          )}

          {/* Pagination */}
          {total > LIMIT && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs">
              <button
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - LIMIT))}
                className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-stone-50 disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-slate-500">
                Page {Math.floor(offset / LIMIT) + 1} of {Math.ceil(total / LIMIT)}
              </span>
              <button
                disabled={offset + LIMIT >= total}
                onClick={() => setOffset(offset + LIMIT)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-stone-50 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
