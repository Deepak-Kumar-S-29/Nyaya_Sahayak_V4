"""Second-stage legal reranker and calibrated relevance scorer.

Refines candidate sections returned by Hybrid Retrieval using:
1. Exact statutory section-number & Act reference alignment
2. Section-heading lexical coverage (statutory headings concisely name the legal rule)
3. Query-to-section dense cosine similarity & lexical BM25 strength
4. Act-scope intent signals (consumer disputes -> CPA, criminal procedure -> BNSS, offences -> BNS)

Produces a calibrated `relevance_score` in [0, 1] suitable for Phase 7 relevance
thresholding and out-of-corpus refusal, distinct from rank-only RRF scores.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set

from backend.preprocessing.normalizer import LegalNormalizer


# Domain anchor terms that strongly indicate a specific Act
_ACT_INTENT_KEYWORDS: Dict[str, Set[str]] = {
    "CPA_2019": {
        "consumer", "product", "defective", "defect", "deficiency", "seller",
        "manufacturer", "ecommerce", "e-commerce", "refund", "warranty",
        "advertisement", "misleading", "unfair", "trade", "commission",
        "redressal", "ccpa", "district", "ncdrc", "scdrc", "mediation",
        "goods", "service", "overcharging", "mrp", "packaging",
    },
    "BNSS_2023": {
        "fir", "bail", "anticipatory", "arrest", "warrant", "summons",
        "police", "investigation", "chargesheet", "magistrate", "remand",
        "custody", "cognizable", "non-cognizable", "bailable", "non-bailable",
        "trial", "appeal", "revision", "maintenance", "zero", "search",
        "seizure", "diary", "witness", "charge", "discharge", "acquittal",
        "plea", "bargaining", "attachment", "proclamation", "inquest",
    },
    "BNS_2023": {
        "murder", "homicide", "theft", "robbery", "dacoity", "extortion",
        "cheating", "fraud", "forgery", "defamation", "stalking", "rape",
        "assault", "hurt", "kidnapping", "abduction", "dowry", "cruelty",
        "abetment", "conspiracy", "treason", "riot", "bribery", "trespass",
        "mischief", "snatching", "organised", "terrorist", "suicide",
        "bigamy", "adultery", "intimidation", "impersonation", "punishment",
        "offence", "negligence", "rash", "driving",
    },
}


class LegalReranker:
    """Transparent feature-based reranker for Indian statutory sections."""

    def __init__(self, normalizer: Optional[LegalNormalizer] = None) -> None:
        self.normalizer = normalizer or LegalNormalizer()

    @staticmethod
    def _infer_act_preferences(query_tokens: Set[str]) -> Dict[str, float]:
        prefs: Dict[str, float] = {}
        for act_id, keywords in _ACT_INTENT_KEYWORDS.items():
            overlap = len(query_tokens & keywords)
            if overlap > 0:
                prefs[act_id] = min(1.0, overlap / 3.0)
        return prefs

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 5,
        query_info: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Rerank hybrid candidates and attach calibrated `relevance_score`."""
        if not candidates:
            return []

        q_info = query_info or self.normalizer.normalize_query(query)
        q_tokens = set(q_info.get("tokens", []))
        section_refs = q_info.get("section_references", [])
        act_prefs = self._infer_act_preferences(q_tokens)

        # Compute max RRF/fusion score among candidates for stable normalization
        max_fusion = max((float(c.get("score", 0.0)) for c in candidates), default=1.0) or 1.0

        reranked: List[Dict[str, Any]] = []
        for cand in candidates:
            act_id = cand["act_id"]
            sec_num = str(cand["section_number"])
            heading_tokens = set(
                self.normalizer.tokenizer.process(
                    f"{cand.get('section_heading', '')} {cand.get('chapter', '')}",
                    remove_stops=True,
                    lemmatize=True,
                )
            )

            # 1. Exact section reference match signal
            exact_act_and_sec = False
            exact_sec_only = False
            for ref in section_refs:
                if ref["section_number"] == sec_num:
                    if ref["act_id"] == act_id:
                        exact_act_and_sec = True
                        break
                    if ref["act_id"] is None:
                        exact_sec_only = True

            # 2. Semantic dense score (already cosine similarity in [0, 1])
            dense_sim = float(cand.get("dense_score", 0.0))

            # 3. Raw BM25 strength mapped smoothly into [0, 1) via saturation curve
            #    Typical strong legal BM25 raw score is 8..25; irrelevant queries are 0..3
            bm25_raw = float(cand.get("bm25_raw_score", 0.0))
            bm25_cal = 1.0 - math.exp(-bm25_raw / 12.0) if bm25_raw > 0 else 0.0

            # 4. Bidirectional F1 section-heading lexical match (favors exact foundational titles like "Theft" over long niche variants)
            sec_heading_only = set(
                self.normalizer.tokenizer.process(
                    cand.get("section_heading", ""),
                    remove_stops=True,
                    lemmatize=True,
                )
            )
            if q_tokens and (sec_heading_only or heading_tokens):
                generic = {"section", "act", "bns", "bnss", "cpa", "2023", "2019", "punishment", "law", "indian", "under", "define", "explain", "what"}
                specific_q = q_tokens - generic
                target_q = specific_q if specific_q else q_tokens
                if sec_heading_only:
                    inter_h = len(target_q & sec_heading_only)
                    q_rec = inter_h / max(len(target_q), 1)
                    h_prec = inter_h / max(len(sec_heading_only), 1)
                    heading_overlap = (2.0 * q_rec * h_prec / (q_rec + h_prec)) if (q_rec + h_prec) > 0 else 0.0
                else:
                    heading_overlap = len(target_q & heading_tokens) / max(len(target_q), 1)
            else:
                heading_overlap = 0.0

            # 5. Act intent bonus (small tie-breaker when user intent clearly points to an Act)
            act_bonus = 0.06 * act_prefs.get(act_id, 0.0)

            # 6. Normalized fusion rank signal
            fusion_norm = float(cand.get("score", 0.0)) / max_fusion

            # Calibrated absolute relevance score in [0, 1]:
            # Grounded directly in absolute semantic similarity + calibrated BM25 + heading match
            # so out-of-corpus queries cannot inflate via rank-only RRF.
            if exact_act_and_sec:
                calibrated_relevance = max(0.95, min(1.0, 0.92 + 0.08 * dense_sim))
            elif exact_sec_only and (dense_sim >= 0.25 or bm25_raw >= 3.0):
                calibrated_relevance = min(0.96, 0.72 + 0.24 * max(dense_sim, bm25_cal))
            else:
                calibrated_relevance = (
                    0.50 * dense_sim
                    + 0.30 * bm25_cal
                    + 0.14 * heading_overlap
                    + act_bonus
                )
                calibrated_relevance = max(0.0, min(1.0, calibrated_relevance))

            # Final ranking score blends calibrated relevance with RRF consensus
            rerank_score = (
                0.78 * calibrated_relevance
                + 0.16 * fusion_norm
                + (0.35 if exact_act_and_sec else (0.15 if exact_sec_only else 0.0))
            )

            item = dict(cand)
            item["relevance_score"] = round(calibrated_relevance, 4)
            item["rerank_score"] = round(min(1.0, rerank_score), 4)
            item["score"] = item["rerank_score"]
            item["signals"] = {
                "dense_cosine": round(dense_sim, 4),
                "bm25_raw": round(bm25_raw, 4),
                "bm25_calibrated": round(bm25_cal, 4),
                "heading_overlap": round(heading_overlap, 4),
                "exact_section_match": exact_act_and_sec or exact_sec_only,
                "rrf_score": round(float(cand.get("rrf_score", 0.0)), 6),
            }
            reranked.append(item)

        reranked.sort(key=lambda x: (-x["rerank_score"], -x["relevance_score"], x["id"]))
        for rank, item in enumerate(reranked[:top_k], start=1):
            item["rank"] = rank
        return reranked[:top_k]
