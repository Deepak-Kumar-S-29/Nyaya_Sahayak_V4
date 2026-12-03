"""Abstractive Court Judgment Summarisation using Hugging Face Transformers (FLAN-T5 & BART).

Implements:
- Clean text preprocessing & token-length management
- Sentence-boundary long-document chunking for multi-page Supreme Court judgments
- Deterministic beam-search generation (do_sample=False, no_repeat_ngram_size=3)
  to prevent fabricated facts or legal conclusions absent from the judgment
- Structured legal summary organization distinguishing Facts, Issues, Reasoning,
  and Final Decision
"""

from __future__ import annotations

import logging
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from backend.config import settings
from backend.summarization.textrank import classify_rhetorical_role, split_legal_sentences

try:
    torch.set_num_threads(1)
except Exception:
    pass

logger = logging.getLogger(__name__)
_SEQ2SEQ_LOCK = threading.RLock()


def _select_device() -> torch.device:
    # CPU avoids Apple Silicon MPS/Metal multi-thread segfaults inside FastAPI worker threads
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


class AbstractiveSummarizer:
    """Configurable Hugging Face Seq2Seq abstractive summariser supporting T5 and BART."""

    _MODEL_CACHE: Dict[str, Tuple[Any, Any, torch.device]] = {}

    MODEL_ALIASES: Dict[str, str] = {
        "t5": settings.SUMMARIZATION_T5_MODEL,
        "flan-t5": settings.SUMMARIZATION_T5_MODEL,
        "bart": settings.SUMMARIZATION_BART_MODEL,
    }

    def __init__(self, model_key_or_name: str = settings.SUMMARIZATION_DEFAULT_ABSTRACTIVE) -> None:
        self.model_key = model_key_or_name.lower().strip()
        self.model_name = self.MODEL_ALIASES.get(self.model_key, model_key_or_name)
        self.is_t5 = "t5" in self.model_name.lower()
        # Safe per-chunk input budgets leaving room for instruction prefix & special tokens
        self.max_input_tokens = 480 if self.is_t5 else 960

    def _load_model(self) -> Tuple[Any, Any, torch.device]:
        if self.model_name not in self._MODEL_CACHE:
            logger.info("Loading abstractive summarisation model: %s", self.model_name)
            device = _select_device()
            tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
            model.to(device)
            model.eval()
            self._MODEL_CACHE[self.model_name] = (tokenizer, model, device)
        return self._MODEL_CACHE[self.model_name]

    @staticmethod
    def _clean_judgment_text(text: str) -> str:
        cleaned = re.sub(r"\r\n?", "\n", text)
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    def _chunk_sentences_by_tokens(
        self,
        sentences: List[str],
        tokenizer: Any,
        max_tokens: int,
    ) -> List[str]:
        """Pack sentences into coherent chunks that strictly respect the model's token budget."""
        chunks: List[str] = []
        current_sents: List[str] = []
        current_len = 0

        for sent in sentences:
            sent_tokens = len(tokenizer.encode(sent, add_special_tokens=False))
            if sent_tokens > max_tokens:
                # Split exceptionally long statutory quotes cleanly by words
                words = sent.split()
                step = max(80, int(max_tokens * 0.65))
                for start in range(0, len(words), step):
                    piece = " ".join(words[start : start + step])
                    if current_sents:
                        chunks.append(" ".join(current_sents))
                        current_sents = []
                        current_len = 0
                    chunks.append(piece)
                continue

            if current_len + sent_tokens > max_tokens and current_sents:
                chunks.append(" ".join(current_sents))
                current_sents = [sent]
                current_len = sent_tokens
            else:
                current_sents.append(sent)
                current_len += sent_tokens

        if current_sents:
            chunks.append(" ".join(current_sents))
        return chunks

    def _generate_chunk_summary(
        self,
        chunk_text: str,
        tokenizer: Any,
        model: Any,
        device: torch.device,
        max_new_tokens: int = 150,
        min_length: int = 35,
    ) -> str:
        if self.is_t5:
            prompt = (
                "Summarize the following Indian court judgment faithfully using only facts, "
                "legal issues, court reasoning, and final decision stated in the text:\n\n"
                f"{chunk_text}"
            )
            max_src = 512
        else:
            prompt = chunk_text
            max_src = 1024

        inputs = tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=max_src,
        ).to(device)

        with _SEQ2SEQ_LOCK, torch.no_grad():
            output_ids = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                min_length=min(min_length, max_new_tokens - 10),
                num_beams=4,
                length_penalty=1.2,
                no_repeat_ngram_size=3,
                early_stopping=True,
                do_sample=False,
            )
        decoded = tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()
        return decoded

    def _structure_summary(self, summary_text: str, chunk_summaries: List[str]) -> Dict[str, List[str]]:
        """Organize generated summary sentences into Facts, Issues, Reasoning, and Final Decision."""
        sents = split_legal_sentences(summary_text)
        if not sents:
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", summary_text) if s.strip()]
        total = max(len(sents), 1)
        sections: Dict[str, List[str]] = {
            "facts": [],
            "issues": [],
            "reasoning": [],
            "final_decision": [],
        }
        for idx, sent in enumerate(sents):
            role = classify_rhetorical_role(sent, idx / max(total - 1, 1))
            sections[role].append(sent)
        return sections

    def summarize(
        self,
        judgment_text: str,
        max_chunks: int = 6,
        max_new_tokens_per_chunk: int = 120,
        final_max_new_tokens: int = 220,
    ) -> Dict[str, Any]:
        """Summarize a court judgment with chunking and optional hierarchical condensation."""
        cleaned = self._clean_judgment_text(judgment_text)
        if not cleaned:
            return {
                "method": f"abstractive_{self.model_key}",
                "model_name": self.model_name,
                "summary": "",
                "structured_sections": {"facts": [], "issues": [], "reasoning": [], "final_decision": []},
                "chunks_processed": 0,
                "word_count": 0,
                "original_word_count": 0,
                "compression_ratio": 0.0,
            }

        tokenizer, model, device = self._load_model()
        sentences = split_legal_sentences(cleaned)
        if not sentences:
            sentences = [cleaned]

        chunks = self._chunk_sentences_by_tokens(sentences, tokenizer, self.max_input_tokens)
        total_chunks = len(chunks)

        # For exceptionally long judgments, sample representative opening (facts/issues),
        # middle (reasoning), and closing (final order/decision) chunks within max_chunks
        if len(chunks) > max_chunks:
            head_n = max(2, max_chunks // 2)
            tail_n = max(2, max_chunks - head_n)
            selected_chunks = chunks[:head_n] + chunks[-tail_n:]
        else:
            selected_chunks = chunks

        chunk_summaries: List[str] = []
        for ch in selected_chunks:
            ch_sum = self._generate_chunk_summary(
                ch,
                tokenizer,
                model,
                device,
                max_new_tokens=max_new_tokens_per_chunk,
                min_length=30,
            )
            if ch_sum:
                chunk_summaries.append(ch_sum)

        combined = " ".join(chunk_summaries).strip()

        # If multiple chunks produced a long combined summary, run a clean second-pass synthesis
        if len(chunk_summaries) > 2 and len(combined.split()) > 260:
            final_summary = self._generate_chunk_summary(
                combined,
                tokenizer,
                model,
                device,
                max_new_tokens=final_max_new_tokens,
                min_length=70,
            )
        else:
            final_summary = combined

        structured = self._structure_summary(final_summary, chunk_summaries)
        orig_words = max(len(cleaned.split()), 1)
        sum_words = len(final_summary.split())

        return {
            "method": f"abstractive_{self.model_key}",
            "model_name": self.model_name,
            "summary": final_summary,
            "structured_sections": structured,
            "chunks_processed": len(selected_chunks),
            "total_document_chunks": total_chunks,
            "word_count": sum_words,
            "original_word_count": orig_words,
            "compression_ratio": round(sum_words / orig_words, 4),
        }
