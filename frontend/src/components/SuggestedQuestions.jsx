import React from 'react';
import { Sparkles, Scale, ShieldCheck, ShoppingBag, Clock } from 'lucide-react';

const SUGGESTED_EN = [
  {
    icon: Scale,
    tag: 'BNS 2023',
    question: 'What is the punishment for murder under Section 103 of BNS?',
  },
  {
    icon: ShieldCheck,
    tag: 'BNSS 2023',
    question: 'How do I file a Zero FIR or electronic FIR with the police under BNSS Section 173?',
  },
  {
    icon: ShoppingBag,
    tag: 'CPA 2019',
    question: 'Where and how can I file a consumer complaint for a defective product under the Consumer Protection Act, 2019?',
  },
  {
    icon: Clock,
    tag: 'Historical Date Check',
    question: 'An incident of theft happened in March 2023. Does BNS 2023 or the old IPC apply?',
  },
];

const SUGGESTED_KN = [
  {
    icon: Scale,
    tag: 'BNS · ಕನ್ನಡ',
    question: 'ಬಿಎನ್ಎಸ್ ಅಡಿಯಲ್ಲಿ ಕೊಲೆಗೆ ಶಿಕ್ಷೆ ಏನು?',
  },
  {
    icon: ShoppingBag,
    tag: 'CPA · ಕನ್ನಡ',
    question: 'ದೋಷಯುಕ್ತ ವಸ್ತುಗಳಿಗೆ ಗ್ರಾಹಕ ದೂರು ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು?',
  },
  {
    icon: ShieldCheck,
    tag: 'BNSS · ಕನ್ನಡ',
    question: 'ಪೊಲೀಸರು ವಾರಂಟ್ ಇಲ್ಲದೆ ಯಾವಾಗ ಬಂಧಿಸಬಹುದು?',
  },
  {
    icon: Sparkles,
    tag: 'BNSS · ಕನ್ನಡ',
    question: 'ನಿರೀಕ್ಷಣಾ ಜಾಮೀನು (Anticipatory Bail) ಪಡೆಯುವುದು ಹೇಗೆ?',
  },
];

export default function SuggestedQuestions({ language, onSelectQuestion }) {
  const showKannada = language === 'kn';
  const items = showKannada ? SUGGESTED_KN : SUGGESTED_EN;
  const secondaryItems = showKannada ? SUGGESTED_EN.slice(0, 2) : SUGGESTED_KN.slice(0, 2);

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <div className="text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-950 text-amber-300 shadow-lg">
          <Scale className="h-7 w-7" />
        </div>
        <h2 className="text-2xl font-bold text-emerald-950">
          {showKannada ? 'ನ್ಯಾಯ ಸಹಾಯಕ — ಭಾರತೀಯ ಕಾನೂನು ಮಾಹಿತಿ ಸಹಾಯಕ' : 'Welcome to Nyaya Sahayak'}
        </h2>
        <p className="mx-auto mt-2 max-w-xl text-sm text-slate-600">
          {showKannada
            ? 'ಭಾರತೀಯ ನ್ಯಾಯ ಸಂಹಿತೆ (BNS 2023), ಭಾರತೀಯ ನಾಗರಿಕ ಸುರಕ್ಷಾ ಸಂಹಿತೆ (BNSS 2023) ಮತ್ತು ಗ್ರಾಹಕ ಸಂರಕ್ಷಣಾ ಕಾಯ್ದೆ 2019 ರ ಅಡಿಯಲ್ಲಿ ಪರಿಶೀಲಿಸಿದ ಕಾನೂನು ಮಾಹಿತಿಯನ್ನು ಪಡೆಯಿರಿ.'
            : 'Ask natural-language legal questions in English or Kannada. Every answer is retrieved from official Gazette texts of BNS 2023, BNSS 2023, and the Consumer Protection Act 2019 with verified citations.'}
        </p>
      </div>

      <div className="mt-7 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {items.map((item, idx) => {
          const Icon = item.icon;
          return (
            <button
              key={idx}
              onClick={() => onSelectQuestion(item.question)}
              className="group flex flex-col items-start rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-amber-400 hover:bg-amber-50/30 hover:shadow"
            >
              <div className="mb-2 flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-800 group-hover:bg-amber-100 group-hover:text-emerald-800">
                  <Icon className="h-4 w-4" />
                </span>
                <span className="text-[11px] font-semibold uppercase tracking-wide text-emerald-800">
                  {item.tag}
                </span>
              </div>
              <p className="text-sm font-medium leading-snug text-slate-800">{item.question}</p>
            </button>
          );
        })}
      </div>

      {/* Cross-language quick examples */}
      <div className="mt-5">
        <p className="mb-2 text-center text-xs font-medium text-slate-500">
          {showKannada ? 'Or ask in English:' : 'ಅಥವಾ ಕನ್ನಡದಲ್ಲಿ ಕೇಳಿ (Or ask in Kannada):'}
        </p>
        <div className="flex flex-wrap justify-center gap-2">
          {secondaryItems.map((item, idx) => (
            <button
              key={idx}
              onClick={() => onSelectQuestion(item.question)}
              className="rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-amber-400 hover:bg-amber-50"
            >
              {item.question}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
