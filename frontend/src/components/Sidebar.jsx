import React from 'react';
import {
  Scale,
  MessageSquare,
  Plus,
  Trash2,
  BookOpen,
  Search,
  FileText,
  BarChart3,
  ShieldAlert,
  X,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'chat', label: 'Legal Assistant', sub: 'RAG Q&A (EN / ಕನ್ನಡ)', icon: MessageSquare },
  { id: 'acts', label: 'Legal Corpus', sub: 'BNS · BNSS · CPA (1001)', icon: BookOpen },
  { id: 'retrieval', label: 'Retrieval Lab', sub: '5-Method IR Comparison', icon: Search },
  { id: 'summarizer', label: 'Judgment Summariser', sub: 'TextRank vs T5 / BART', icon: FileText },
  { id: 'evaluation', label: 'Evaluation Metrics', sub: 'P@K · MRR · ROUGE', icon: BarChart3 },
  { id: 'history', label: 'History', sub: 'Saved Q&A · delete any', icon: Trash2 },
  { id: 'upload', label: 'Upload', sub: 'Judgment / Act files', icon: FileText },
  { id: 'graphs', label: 'Graphs', sub: 'Retrieval + ROUGE charts', icon: BarChart3 },
  { id: 'settings', label: 'Settings', sub: 'Gemini key · AI mode', icon: Scale },
];

export default function Sidebar({
  activeTab,
  setActiveTab,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  mobileOpen,
  onCloseMobile,
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-emerald-950/50 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-emerald-950 text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between border-b border-emerald-700/80 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/20 ring-1 ring-amber-400/40">
              <Scale className="h-5 w-5 text-amber-300" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">Nyaya Sahayak <span className="ml-1 rounded bg-amber-500 px-1.5 py-0.5 text-[10px] font-bold text-emerald-950">V4</span></h1>
              <p className="text-[11px] font-medium text-amber-200/80">ನ್ಯಾಯ ಸಹಾಯಕ · Indian Legal AI</p>
            </div>
          </div>
          <button
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-emerald-950 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* New Conversation Button */}
        <div className="p-3">
          <button
            onClick={() => {
              onNewConversation();
              setActiveTab('chat');
              onCloseMobile();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-amber-500 px-3.5 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-amber-500"
          >
            <Plus className="h-4 w-4" />
            New Conversation
          </button>
        </div>

        {/* Primary Module Navigation */}
        <nav className="space-y-1 px-3 pb-3">
          <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace Modules
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveTab(item.id);
                  onCloseMobile();
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left transition ${
                  active
                    ? 'bg-emerald-800/90 text-white ring-1 ring-amber-400/30'
                    : 'text-slate-300 hover:bg-emerald-950 hover:text-white'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-amber-300' : 'text-slate-400'}`} />
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium">{item.label}</div>
                  <div className="truncate text-[11px] text-slate-400">{item.sub}</div>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Conversation History */}
        <div className="flex min-h-0 flex-1 flex-col border-t border-emerald-800 px-3 pt-3">
          <div className="mb-1.5 flex items-center justify-between px-2">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Conversation History
            </p>
            <span className="rounded-full bg-emerald-950 px-1.5 py-0.5 text-[10px] text-slate-400">
              {conversations.length}
            </span>
          </div>

          <div className="flex-1 space-y-1 overflow-y-auto pr-1">
            {conversations.length === 0 ? (
              <p className="px-2 py-4 text-xs text-slate-500">
                No saved conversations yet. Ask a legal question to begin.
              </p>
            ) : (
              conversations.map((conv) => {
                const isSelected = activeTab === 'chat' && conv.id === activeConversationId;
                return (
                  <div
                    key={conv.id}
                    className={`group flex items-center justify-between rounded-lg px-2.5 py-2 text-xs transition ${
                      isSelected
                        ? 'bg-amber-500/20 text-white ring-1 ring-amber-400/40'
                        : 'text-slate-300 hover:bg-emerald-950/80'
                    }`}
                  >
                    <button
                      onClick={() => {
                        onSelectConversation(conv.id);
                        setActiveTab('chat');
                        onCloseMobile();
                      }}
                      className="min-w-0 flex-1 text-left"
                      title={conv.title}
                    >
                      <div className="truncate font-medium">{conv.title}</div>
                      <div className="mt-0.5 text-[10px] text-slate-400">
                        {conv.language === 'kn' ? 'ಕನ್ನಡ' : 'English'} · {conv.message_count || 0} msgs
                      </div>
                    </button>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteConversation(conv.id);
                      }}
                      className="ml-1.5 rounded p-1 text-slate-500 opacity-0 transition hover:bg-emerald-800 hover:text-rose-300 group-hover:opacity-100"
                      title="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Persistent Legal Info Notice */}
        <div className="border-t border-emerald-800 bg-emerald-950/60 p-3.5">
          <div className="flex items-start gap-2 text-[11px] leading-relaxed text-slate-300">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <p>
              General Indian legal information only — <strong className="text-white">not legal advice</strong>.
              Always verify with a qualified advocate.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
