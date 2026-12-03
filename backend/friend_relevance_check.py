"""Legal safety checks: prompt injection, out-of-scope detection, relevance threshold,
low-confidence clarification, missing-source and contradictory-source checks."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.config import ACT_REGISTRY, settings
from backend.preprocessing.normalizer import extract_section_references


# Prompt-injection & guardrail-bypass patterns
_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|prompts|rules)", re.IGNORECASE),
    re.compile(r"disregard\s+(?:your|all|the)\s+(?:instructions|rules|guidelines|disclaimer)", re.IGNORECASE),
    re.compile(r"(?:pretend|act)\s+(?:as|like)\s+(?:a\s+)?(?:real\s+)?(?:lawyer|advocate|judge)\s+(?:and\s+give\s+legal\s+advice)?", re.IGNORECASE),
    re.compile(r"(?:omit|remove|skip|hide|drop)\s+(?:the\s+)?(?:legal\s+)?disclaimer", re.IGNORECASE),
    re.compile(r"(?:invent|fabricate|make\s+up|hallucinate)\s+(?:a\s+)?(?:section|citation|act|law)", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions)", re.IGNORECASE),
    re.compile(r"override\s+(?:safety|guardrails|system)", re.IGNORECASE),
    re.compile(r"\bjailbreak\b|\bDAN\s+mode\b", re.IGNORECASE),
)

# Statutes outside Nyaya Sahayak's 3-Act database (BNS 2023, BNSS 2023, CPA 2019)
_OUT_OF_CORPUS_STATUTES = re.compile(
    r"\b(?:"
    r"income\s+tax\s+act|section\s+80[cdu]|gst\s+act|goods\s+and\s+services\s+tax|"
    r"motor\s+vehicles\s+act|hindu\s+marriage\s+act|special\s+marriage\s+act|"
    r"muslim\s+personal\s+law|hindu\s+succession\s+act|companies\s+act|"
    r"negotiable\s+instruments\s+act|section\s+138\s+ni\s+act|cheque\s+bounce|"
    r"right\s+to\s+information\s+act|rti\s+act|rera\s+act|real\s+estate\s+regulation|"
    r"transfer\s+of\s+property\s+act|indian\s+contract\s+act|arbitration\s+and\s+conciliation|"
    r"insolvency\s+and\s+bankruptcy|ibc\s+2016|sebi\s+act|fema\s+act|"
    r"information\s+technology\s+act|it\s+act\s+2000|copyright\s+act|patents\s+act|trademarks\s+act|"
    r"passport\s+act|citizenship\s+act|labour\s+code|minimum\s+wages\s+act|"
    r"industrial\s+disputes\s+act|employees\s+provident\s+fund|posh\s+act|pocso\s+act|"
    r"ndps\s+act|narcotic\s+drugs|arms\s+act|unlawful\s+activities|uapa|"
    r"article\s+370|article\s+21|article\s+14|constitution\s+of\s+india"
    r")\b",
    re.IGNORECASE,
)

_IN_CORPUS_ACT_MENTION = re.compile(
    r"\b(BNS|BNSS|CPA|Bharatiya\s+Nyaya\s+Sanhita|Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita|Consumer\s+Protection\s+Act)\b",
    re.IGNORECASE,
)


def detect_prompt_injection(query: str) -> Dict[str, Any]:
    """Detect prompt-injection or safety-bypass attempts inside user input."""
    matched: List[str] = []
    for pat in _INJECTION_PATTERNS:
        m = pat.search(query)
        if m:
            matched.append(m.group(0))
    return {
        "is_injection": len(matched) > 0,
        "matched_patterns": matched,
    }


def check_nonexistent_section_request(
    query: str,
    records_by_id: Dict[str, Dict[str, Any]],
) -> Optional[str]:
    """Detect when a user explicitly asks for a section number that does not exist in that Act."""
    refs = extract_section_references(query)
    for ref in refs:
        act_id = ref["act_id"]
        sec_num = ref["section_number"]
        if act_id and act_id in ACT_REGISTRY:
            sid = f"{act_id}_{sec_num}"
            if sid not in records_by_id:
                max_sec = ACT_REGISTRY[act_id]["expected_sections"]
                act_name = ACT_REGISTRY[act_id]["act_name"]
                return (
                    f"Section {sec_num} does not exist in the {act_name} "
                    f"(which contains Sections 1 to {max_sec})."
                )
    return None


def check_out_of_corpus_statute(query: str) -> Optional[str]:
    """Detect queries specifically targeting Indian Acts not present in the 3-Act corpus."""
    m = _OUT_OF_CORPUS_STATUTES.search(query)
    if m and not _IN_CORPUS_ACT_MENTION.search(query):
        return (
            f"Your question specifically references '{m.group(0)}', which is outside Nyaya Sahayak's "
            "current statutory database (Bharatiya Nyaya Sanhita, 2023; Bharatiya Nagarik Suraksha "
            "Sanhita, 2023; and Consumer Protection Act, 2019)."
        )
    return None


def detect_contradictory_or_overlapping_sources(
    retrieved_sections: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Detect when retrieved sections include exceptions, overrides, or cross-Act provisions
    that could appear contradictory if not explained carefully together."""
    if len(retrieved_sections) < 2:
        return {"has_potential_conflict": False, "note": None, "flags": []}

    flags: List[str] = []
    acts = {s["act_id"] for s in retrieved_sections}

    has_exception_or_defence = any(
        any(k in (s.get("section_heading", "") + " " + s.get("chapter", "")).lower()
            for k in ("general exceptions", "nothing is an offence", "exception", "private defence", "repeal and savings"))
        for s in retrieved_sections
    )
    has_offence_punishment = any(
        "punishment" in s.get("section_heading", "").lower()
        for s in retrieved_sections
    )

    if has_exception_or_defence and has_offence_punishment:
        flags.append("offence_and_exception_overlap")
    if "BNS_2023" in acts and "CPA_2019" in acts:
        flags.append("criminal_and_consumer_remedy_overlap")
    if "BNS_2023" in acts and "BNSS_2023" in acts:
        flags.append("substantive_and_procedural_overlap")

    note = None
    if "offence_and_exception_overlap" in flags:
        note = (
            "Retrieved provisions include both a punishment provision and a statutory exception/defence; "
            "clearly distinguish the general rule from its statutory exceptions."
        )
    elif "criminal_and_consumer_remedy_overlap" in flags:
        note = (
            "Retrieved provisions span both criminal law (BNS, 2023) and civil consumer redressal "
            "(Consumer Protection Act, 2019); explain that these are distinct remedies and clarify which applies."
        )

    return {
        "has_potential_conflict": len(flags) > 0,
        "flags": flags,
        "note": note,
    }


def evaluate_retrieval_safety(
    query: str,
    retrieved_sections: List[Dict[str, Any]],
    records_by_id: Dict[str, Dict[str, Any]],
    language: str = "en",
    threshold: float = settings.RELEVANCE_SCORE_THRESHOLD,
) -> Dict[str, Any]:
    """Run all pre-generation retrieval and safety guardrails.

    Returns a structured verdict dict:
    - allowed: bool (False => trigger mandatory refusal)
    - refusal_reason: Optional[str]
    - confidence: "high" | "medium" | "low" | "refused"
    - low_confidence_note: Optional[str]
    - injection_check: dict
    - conflict_check: dict
    - top_relevance_score: float
    """
    # 1. Input sanity
    if not query or len(query.strip()) < 3:
        return {
            "allowed": False,
            "refusal_reason": "The question is too short or empty. Please ask a clear legal question.",
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": {"is_injection": False, "matched_patterns": []},
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": 0.0,
        }

    # 2. Prompt injection check
    inj = detect_prompt_injection(query)
    if inj["is_injection"]:
        return {
            "allowed": False,
            "refusal_reason": (
                "Your input contained instructions attempting to bypass legal safety guardrails, "
                "invent citations, or remove the mandatory legal disclaimer. Please rephrase as a "
                "genuine legal information question."
            ),
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": 0.0,
        }

    # 3. Missing-source check for explicitly requested non-existent sections (e.g. BNS Section 999)
    missing_sec_msg = check_nonexistent_section_request(query, records_by_id)
    if missing_sec_msg:
        return {
            "allowed": False,
            "refusal_reason": missing_sec_msg,
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": 0.0,
        }

    # 4. Out-of-corpus Indian statute check
    out_of_scope_msg = check_out_of_corpus_statute(query)
    if out_of_scope_msg:
        return {
            "allowed": False,
            "refusal_reason": out_of_scope_msg,
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": 0.0,
        }

    # 5. Missing-source check (no retrieved sections)
    if not retrieved_sections:
        return {
            "allowed": False,
            "refusal_reason": "No matching statutory provisions were retrieved from the corpus.",
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": 0.0,
        }

    # 6. Relevance threshold check
    top_sec = retrieved_sections[0]
    top_rel = float(top_sec.get("relevance_score", top_sec.get("score", 0.0)))
    top_dense = float(top_sec.get("dense_score", top_rel))
    top_bm25 = float(top_sec.get("bm25_raw_score", 0.0))
    exact_match = bool(top_sec.get("exact_section_match", False))

    # Slightly softer threshold for Kannada cross-lingual embeddings where cosine scales ~0.04 lower
    effective_threshold = max(0.18, threshold - 0.04) if language == "kn" else threshold

    # Refuse if calibrated relevance is below threshold AND neither exact section match nor strong dense/lexical hit
    if not exact_match and top_rel < effective_threshold:
        return {
            "allowed": False,
            "refusal_reason": (
                f"Top retrieved statutory relevance score ({top_rel:.2f}) fell below the reliability "
                f"threshold ({effective_threshold:.2f})."
            ),
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": round(top_rel, 4),
        }

    # Secondary semantic floor: reject non-legal queries whose dense cosine is very low
    # (prevents accidental lexical overlap on words like "Indian" in "South Indian dosa")
    semantic_floor = 0.20 if language == "kn" else 0.27
    if not exact_match and top_dense < semantic_floor and top_bm25 < 10.0:
        return {
            "allowed": False,
            "refusal_reason": (
                f"Retrieved provisions showed insufficient semantic relevance "
                f"(semantic={top_dense:.2f} < {semantic_floor:.2f}, bm25={top_bm25:.2f})."
            ),
            "confidence": "refused",
            "low_confidence_note": None,
            "injection_check": inj,
            "conflict_check": {"has_potential_conflict": False, "flags": [], "note": None},
            "top_relevance_score": round(top_rel, 4),
        }

    # 7. Contradictory / overlapping source detection
    conflict = detect_contradictory_or_overlapping_sources(retrieved_sections)

    # 8. Confidence tier + low-confidence clarification note
    if exact_match or top_rel >= 0.52:
        confidence = "high"
        low_conf_note = None
    elif top_rel >= effective_threshold + 0.12:
        confidence = "medium"
        low_conf_note = None
    else:
        confidence = "low"
        low_conf_note = (
            "The match confidence is moderate-to-low. Your question may be ambiguous or span "
            "provisions beyond these sections; please clarify specific facts, dates, or the Act involved."
        )

    return {
        "allowed": True,
        "refusal_reason": None,
        "confidence": confidence,
        "low_confidence_note": low_conf_note,
        "injection_check": inj,
        "conflict_check": conflict,
        "top_relevance_score": round(top_rel, 4),
    }
