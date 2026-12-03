"""Citation extraction and strict corpus/context verification for RAG outputs.

Before returning any answer to the user, validates every citation against:
1. Corpus existence: Does the cited Act exist in the corpus?
2. Section existence: Does the cited section number exist under that Act?
3. Retrieval membership: Was the cited section actually present in the retrieved context?
4. Claim-support check: Does the cited section's text substantively overlap with the
   generated answer / associated claim?

Any unsupported, hallucinated, or out-of-context citations are flagged and stripped.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.preprocessing.tokenizer import LegalTokenizer


_CITED_IDS_LINE_RE = re.compile(r"CITED_IDS\s*:\s*([^\n]+)", re.IGNORECASE)
_SOURCE_ID_TOKEN_RE = re.compile(r"\b((?:BNS_2023|BNSS_2023|CPA_2019)_\d{1,3})\b")

# Detect inline statutory mentions in answer text to catch unverified / hallucinated citations
_INLINE_CITATION_PATTERNS = (
    # "Section 103 of the Bharatiya Nyaya Sanhita, 2023" / "Section 35 of Consumer Protection Act"
    re.compile(
        r"\bSection\s+(\d{1,3}[A-Za-z]?)\s+of\s+(?:the\s+)?"
        r"(Bharatiya\s+Nyaya\s+Sanhita|Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita|"
        r"Consumer\s+Protection\s+Act|BNS|BNSS|CPA|Indian\s+Penal\s+Code|IPC|CrPC)\b",
        re.IGNORECASE,
    ),
    # "BNS Section 103", "BNSS - Section 173", "CPA 2019 Section 35"
    re.compile(
        r"\b(Bharatiya\s+Nyaya\s+Sanhita|Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita|"
        r"Consumer\s+Protection\s+Act|BNS|BNSS|CPA|Indian\s+Penal\s+Code|IPC|CrPC)"
        r"(?:,?\s*20\d{2})?\s*[-–—:,]?\s*Section\s+(\d{1,3}[A-Za-z]?)\b",
        re.IGNORECASE,
    ),
)

_ACT_NAME_NORMALIZATION: Dict[str, Optional[str]] = {
    "bharatiya nyaya sanhita": "BNS_2023",
    "bns": "BNS_2023",
    "bharatiya nagarik suraksha sanhita": "BNSS_2023",
    "bnss": "BNSS_2023",
    "consumer protection act": "CPA_2019",
    "cpa": "CPA_2019",
    # Historical acts (valid to mention in transitional/repeal context if retrieved section cites them)
    "indian penal code": None,
    "ipc": None,
    "crpc": None,
}


class CitationValidator:
    """Validates LLM citations strictly against the official corpus and retrieved context."""

    def __init__(
        self,
        records_by_id: Dict[str, Dict[str, Any]],
        tokenizer: Optional[LegalTokenizer] = None,
    ) -> None:
        self.records_by_id = records_by_id
        self.valid_act_ids: Set[str] = {r["act_id"] for r in records_by_id.values()}
        self.tokenizer = tokenizer or LegalTokenizer()

    def strip_cited_ids_trailer(self, raw_answer: str) -> Tuple[str, List[str]]:
        """Extract declared CITED_IDS trailer and return clean prose answer + declared IDs."""
        declared: List[str] = []
        for m in _CITED_IDS_LINE_RE.finditer(raw_answer):
            declared.extend(_SOURCE_ID_TOKEN_RE.findall(m.group(1)))

        clean_answer = _CITED_IDS_LINE_RE.sub("", raw_answer).strip()
        # Clean stray trailing markdown separators or brackets
        clean_answer = re.sub(r"\n{3,}", "\n\n", clean_answer).strip()
        return clean_answer, list(dict.fromkeys(declared))

    def extract_inline_citations(self, answer_text: str) -> List[Dict[str, Optional[str]]]:
        """Extract all inline Act + Section citations appearing in the generated prose."""
        found: List[Dict[str, Optional[str]]] = []
        seen: Set[Tuple[Optional[str], str]] = set()

        for pat_idx, pat in enumerate(_INLINE_CITATION_PATTERNS):
            for match in pat.finditer(answer_text):
                if pat_idx == 0:
                    sec_num, act_raw = match.group(1), match.group(2)
                else:
                    act_raw, sec_num = match.group(1), match.group(2)
                act_key = re.sub(r"\s+", " ", act_raw.strip().lower())
                act_id = _ACT_NAME_NORMALIZATION.get(act_key)
                sec_clean = sec_num.lstrip("0") or "0"
                pair = (act_id, sec_clean)
                if pair not in seen:
                    seen.add(pair)
                    found.append(
                        {
                            "act_raw": act_raw.strip(),
                            "act_id": act_id,
                            "section_number": sec_clean,
                            "source_id": f"{act_id}_{sec_clean}" if act_id else None,
                        }
                    )

        # Also catch bare [BNS_2023_103] style tags in prose
        for sid in _SOURCE_ID_TOKEN_RE.findall(answer_text):
            act_id, sec_clean = sid.rsplit("_", 1)
            pair = (act_id, sec_clean)
            if pair not in seen:
                seen.add(pair)
                found.append(
                    {
                        "act_raw": act_id,
                        "act_id": act_id,
                        "section_number": sec_clean,
                        "source_id": sid,
                    }
                )
        return found

    def _check_claim_support(
        self,
        answer_text: str,
        section_record: Dict[str, Any],
        language: str = "en",
    ) -> Tuple[bool, float]:
        """Verify that the cited section's text substantively aligns with the answer.

        For English answers, measures content-token overlap between the answer and the
        cited statutory heading + body. For Kannada answers (which mix Kannada prose with
        English statutory identifiers), verifies section number / heading / English term
        alignment alongside retrieval membership.
        """
        sec_num = str(section_record["section_number"])
        sec_tokens = set(
            self.tokenizer.process(
                f"{section_record['section_heading']} {section_record['original_text']}",
                remove_stops=True,
                lemmatize=True,
            )
        )
        ans_tokens = set(self.tokenizer.process(answer_text, remove_stops=True, lemmatize=True))

        # Remove generic legal scaffolding tokens before checking substantive overlap
        generic = {"section", "act", "bns", "bnss", "cpa", "2023", "2019", "indian", "law", "shall", "may"}
        substantive_sec = sec_tokens - generic
        substantive_ans = ans_tokens - generic

        overlap_tokens = substantive_sec & substantive_ans
        overlap_ratio = len(overlap_tokens) / max(min(len(substantive_ans), 12), 1)

        if language == "kn":
            # Kannada answers contain Kannada script tokens + English Act/section markers
            has_sec_mention = sec_num in answer_text or len(overlap_tokens) >= 1
            return has_sec_mention, round(max(overlap_ratio, 0.5 if has_sec_mention else 0.0), 4)

        # English answer: require at least 2 substantive shared legal/content terms OR section mention + 1 term
        supported = len(overlap_tokens) >= 2 or (sec_num in answer_text and len(overlap_tokens) >= 1)
        return supported, round(min(1.0, overlap_ratio), 4)

    def validate(
        self,
        raw_answer: str,
        retrieved_sections: List[Dict[str, Any]],
        language: str = "en",
    ) -> Dict[str, Any]:
        """Validate all citations in an LLM response against corpus and retrieved context.

        Returns a validation report with:
        - clean_answer: answer prose with CITED_IDS trailer removed
        - verified_citations: list of fully verified citation objects
        - rejected_citations: list of invalid/out-of-context/unsupported citations with reasons
        - all_citations_valid: bool (True if no hallucinated citations were found)
        - unsupported_citation_count: int
        """
        clean_answer, declared_ids = self.strip_cited_ids_trailer(raw_answer)
        retrieved_by_id = {s["id"]: s for s in retrieved_sections}
        inline_cites = self.extract_inline_citations(clean_answer)

        candidate_ids: List[str] = []
        rejected: List[Dict[str, Any]] = []

        # 1. Check declared CITED_IDS
        for sid in declared_ids:
            if sid not in self.records_by_id:
                rejected.append({"citation": sid, "reason": "Cited Act or section does not exist in corpus."})
            elif sid not in retrieved_by_id:
                rejected.append({"citation": sid, "reason": "Citation was not present in the retrieved legal context."})
            elif sid not in candidate_ids:
                candidate_ids.append(sid)

        # 2. Check inline prose citations to detect fabricated / hallucinated sections
        for cite in inline_cites:
            sid = cite["source_id"]
            if sid is None:
                # Historical Act reference (IPC / CrPC): allow if mentioned in retrieved repeal/context text
                mentioned_in_ctx = any(
                    (cite["act_raw"].lower() in s.get("original_text", "").lower())
                    or ("repeal" in s.get("section_heading", "").lower())
                    for s in retrieved_sections
                )
                if not mentioned_in_ctx:
                    rejected.append(
                        {
                            "citation": f"{cite['act_raw']} Section {cite['section_number']}",
                            "reason": "Referenced historical Act outside supplied context.",
                        }
                    )
                continue

            if sid not in self.records_by_id:
                rejected.append(
                    {
                        "citation": f"{cite['act_raw']} Section {cite['section_number']}",
                        "reason": "Cited section does not exist in the official Act corpus.",
                    }
                )
            elif sid not in retrieved_by_id:
                rejected.append(
                    {
                        "citation": sid,
                        "reason": "Cited section exists in corpus but was NOT in the retrieved context.",
                    }
                )
            elif sid not in candidate_ids:
                candidate_ids.append(sid)

        # 3. Verify claim support for each retrieved candidate citation
        verified: List[Dict[str, Any]] = []
        for sid in candidate_ids:
            rec = self.records_by_id[sid]
            supported, support_score = self._check_claim_support(clean_answer, rec, language=language)
            if not supported:
                rejected.append(
                    {
                        "citation": sid,
                        "reason": "Cited statutory text does not sufficiently support the generated explanation.",
                    }
                )
                continue
            verified.append(
                {
                    "act_id": rec["act_id"],
                    "act_name": rec["act_name"],
                    "chapter": rec.get("chapter", ""),
                    "section_number": rec["section_number"],
                    "section_heading": rec["section_heading"],
                    "source_id": rec["id"],
                    "effective_date": rec.get("effective_date", ""),
                    "source": rec.get("source", ""),
                    "original_text": rec["original_text"],
                    "support_score": support_score,
                    "verified": True,
                }
            )

        # If the model answered accurately from context but omitted explicit CITED_IDS / standard formatting,
        # attach only retrieved sections that genuinely pass claim-support verification.
        if not verified and retrieved_sections:
            for sec in retrieved_sections[:3]:
                rec = self.records_by_id.get(sec["id"])
                if not rec:
                    continue
                supported, support_score = self._check_claim_support(clean_answer, rec, language=language)
                if supported:
                    verified.append(
                        {
                            "act_id": rec["act_id"],
                            "act_name": rec["act_name"],
                            "chapter": rec.get("chapter", ""),
                            "section_number": rec["section_number"],
                            "section_heading": rec["section_heading"],
                            "source_id": rec["id"],
                            "effective_date": rec.get("effective_date", ""),
                            "source": rec.get("source", ""),
                            "original_text": rec["original_text"],
                            "support_score": support_score,
                            "verified": True,
                        }
                    )

        # Strip explicitly fabricated inline section references from clean_answer if any were rejected
        sanitized_answer = clean_answer
        for rej in rejected:
            cite_str = rej["citation"]
            if cite_str in sanitized_answer and "does not exist" in rej["reason"]:
                sanitized_answer = sanitized_answer.replace(cite_str, "[unverified citation removed]")

        return {
            "clean_answer": sanitized_answer,
            "verified_citations": verified,
            "rejected_citations": rejected,
            "all_citations_valid": len(rejected) == 0,
            "unsupported_citation_count": len(rejected),
        }
