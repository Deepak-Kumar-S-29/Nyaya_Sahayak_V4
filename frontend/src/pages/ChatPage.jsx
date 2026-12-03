import React, { useState, useRef, useEffect } from 'react';
import { Send, Loader2, Eraser, Filter, AlertCircle, Mic } from 'lucide-react';

// V4 voice (from Deepak's V3): Web Speech API, Chrome/Edge. Continuous listening,
// auto-restart on silence, up to MIC_LISTEN_SECONDS = 60. Tap mic again to stop.
import ChatMessage from '../components/ChatMessage';
import SuggestedQuestions from '../components/SuggestedQuestions';

export default function ChatPage({
  messages,
  language,
  actFilter,
  setActFilter,
  loading,
  error,
  onSendMessage,
  onClearConversation,
  onOpenSection,
}) {
  const [input, setInput] = useState('');
  const [listening, setListening] = useState(false);
  const recogRef = useRef(null);
  const MIC_LISTEN_SECONDS = 60;

  const toggleMic = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { alert('Voice input is not supported in this browser — use Chrome or Edge.'); return; }
    if (listening) { recogRef.current?.stop(); setListening(false); return; }
    const rec = new SR();
    rec.lang = language === 'kn' ? 'kn-IN' : 'en-IN';
    rec.continuous = true; rec.interimResults = true;
    let finalText = '';
    const started = Date.now();
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) {
          finalText += e.results[i][0].transcript;
          setInput(finalText);
          if (finalText.trim()) { onSendMessage(finalText.trim()); setInput(''); rec.stop(); setListening(false); }
        }
      }
    };
    rec.onend = () => { if (listening && Date.now() - started < MIC_LISTEN_SECONDS * 1000) { try { rec.start(); } catch (_) {} } else setListening(false); };
    rec.onerror = () => setListening(false);
    recogRef.current = rec; rec.start(); setListening(true);
  };
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    onSendMessage(input);
    setInput('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="flex h-full flex-col">
      {/* Scrollable Chat Stream */}
      <div className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        {messages.length === 0 ? (
          <SuggestedQuestions
            language={language}
            onSelectQuestion={(q) => onSendMessage(q)}
          />
        ) : (
          <div className="mx-auto max-w-4xl space-y-5">
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                onOpenSection={onOpenSection}
              />
            ))}

            {loading && (
              <div className="flex items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50/70 px-4 py-3.5 text-sm text-emerald-950">
                <Loader2 className="h-5 w-5 animate-spin text-amber-600" />
                <div>
                  <p className="font-semibold">Searching official legal corpus & validating citations...</p>
                  <p className="text-xs text-slate-600">
                    Running Hybrid Retrieval (BM25 + FAISS) → Safety & Date Checks → Grounded LLM Generation
                  </p>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Error Banner */}
      {error && (
        <div className="mx-4 mb-2 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 sm:mx-6">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Chat Composer Footer */}
      <div className="border-t border-slate-200 bg-white px-4 py-3.5 sm:px-6">
        <div className="mx-auto max-w-4xl">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Filter className="h-3.5 w-3.5" />
              <span>Scope:</span>
              <select
                value={actFilter}
                onChange={(e) => setActFilter(e.target.value)}
                className="rounded-md border border-slate-200 bg-stone-50 px-2 py-0.5 text-xs font-medium text-slate-700 focus:border-amber-500 focus:outline-none"
              >
                <option value="">All 3 Acts (BNS · BNSS · CPA)</option>
                <option value="BNS_2023">Bharatiya Nyaya Sanhita (BNS), 2023</option>
                <option value="BNSS_2023">Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023</option>
                <option value="CPA_2019">Consumer Protection Act, 2019</option>
              </select>
            </div>

            {messages.length > 0 && (
              <button
                onClick={onClearConversation}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-500 transition hover:bg-slate-100 hover:text-rose-600"
              >
                <Eraser className="h-3.5 w-3.5" />
                Clear Conversation
              </button>
            )}
          </div>

          <form onSubmit={handleSubmit} className="flex items-end gap-2.5">
            <button type="button" onClick={toggleMic} title="Voice input (mic, up to 60s)"
              className={`shrink-0 rounded-xl p-2.5 ${listening ? 'bg-rose-500 text-white' : 'bg-amber-500 text-white hover:bg-amber-600'}`}>
              <Mic className="h-5 w-5" />
            </button>
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                language === 'kn'
                  ? 'ನಿಮ್ಮ ಕಾನೂನು ಪ್ರಶ್ನೆಯನ್ನು ಕನ್ನಡದಲ್ಲಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಇಲ್ಲಿ ಬರೆಯಿರಿ... (Enter ಒತ್ತಿ)'
                  : 'Ask an Indian legal question in English or Kannada (e.g., "What is the punishment for cheating under BNS?" or "ಬಿಎನ್ಎಸ್ ಅಡಿಯಲ್ಲಿ ಕಳ್ಳತನಕ್ಕೆ ಶಿಕ್ಷೆ ಏನು?")...'
              }
              disabled={loading}
              className="flex-1 resize-none rounded-xl border border-slate-300 bg-stone-50 px-4 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-amber-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-amber-500/20 disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-emerald-950 px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-950 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
