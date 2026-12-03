"""Pydantic request and response schemas for Nyaya Sahayak FastAPI endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=3000, description="Citizen's legal question in English or Kannada")
    language: Optional[Literal["auto", "en", "kn"]] = Field(
        default="auto",
        description="Preferred answer language ('auto', 'en', or 'kn')",
    )
    conversation_id: Optional[str] = Field(default=None, description="Optional conversation ID for history tracking")
    retrieval_method: Literal["boolean", "tfidf", "bm25", "dense", "dense_multilingual", "hybrid", "hybrid_weighted"] = Field(
        default="hybrid",
        description="Retrieval engine to use",
    )
    top_k: int = Field(default=5, ge=1, le=10)
    act_filter: Optional[Literal["BNS_2023", "BNSS_2023", "CPA_2019"]] = Field(default=None)

    @field_validator("question")
    @classmethod
    def strip_question(cls, v: str) -> str:
        return v.strip()


class CitationItem(BaseModel):
    act_id: str
    act_name: str
    chapter: str = ""
    section_number: str
    section_heading: str
    source_id: str
    effective_date: str = ""
    source: str = ""
    original_text: str
    support_score: float = 0.0
    verified: bool = True


class RetrievedSectionItem(BaseModel):
    id: str
    act_id: str
    act_name: str
    chapter: str = ""
    section_number: str
    section_heading: str
    original_text: str
    effective_date: str = ""
    source: str = ""
    score: float
    relevance_score: Optional[float] = None
    rank: int
    method: str
    signals: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    language: str
    detected_language: str
    refused: bool
    refusal_reason: Optional[str] = None
    citations: List[CitationItem]
    rejected_citations: List[Dict[str, Any]] = Field(default_factory=list)
    sources: List[RetrievedSectionItem]
    confidence: str
    relevance_score: float
    date_applicability: Dict[str, Any]
    safety_checks: Dict[str, Any]
    disclaimer: str
    model: str
    provider: str
    retrieval_method: str


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    method: Literal["boolean", "tfidf", "bm25", "dense", "dense_multilingual", "hybrid", "hybrid_weighted"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)
    act_filter: Optional[Literal["BNS_2023", "BNSS_2023", "CPA_2019"]] = None
    language: Optional[Literal["auto", "en", "kn"]] = "auto"
    compare_all: bool = Field(
        default=False,
        description="If True, also return side-by-side results across all 5 retrieval methods",
    )


class RetrieveResponse(BaseModel):
    query: str
    method: str
    detected_language: str
    section_references: List[Dict[str, Optional[str]]]
    results: List[RetrievedSectionItem]
    comparison: Optional[Dict[str, List[RetrievedSectionItem]]] = None


class ActSummaryItem(BaseModel):
    act_id: str
    act_name: str
    short_name: str
    act_number: str
    effective_date: str
    effective_date_notes: str
    law_type: str
    replaces: str
    savings_section: str
    section_count: int
    chapter_count: int
    source: str
    source_url: str
    document_version: str


class SectionDetailResponse(BaseModel):
    id: str
    act_id: str
    act_name: str
    short_name: str
    chapter: str
    chapter_number: str
    chapter_title: str
    sub_heading: Optional[str] = None
    section_number: str
    section_heading: str
    subsection: List[str] = Field(default_factory=list)
    subsections: List[Dict[str, str]] = Field(default_factory=list)
    original_text: str
    effective_date: str
    law_type: str
    source: str
    source_url: str
    document_version: str
    page_start: int
    page_end: int


class SummarizeRequest(BaseModel):
    judgment_text: Optional[str] = Field(default=None, max_length=120000)
    judgment_id: Optional[str] = Field(default=None, description="Optional ID from bundled Supreme Court judgments")
    title: Optional[str] = Field(default=None, max_length=250)
    num_sentences: int = Field(default=7, ge=2, le=20)
    abstractive_model: Literal["t5", "bart"] = Field(default="t5")
    reference_summary: Optional[str] = Field(default=None, max_length=30000)


class SummarizeResponse(BaseModel):
    summary_id: str
    title: str
    original_word_count: int
    extractive: Dict[str, Any]
    abstractive: Dict[str, Any]
    rouge_comparison: Optional[Dict[str, Any]] = None
    grounding_comparison: Dict[str, Any]
    disclaimer: str


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Legal Consultation", max_length=120)
    language: Literal["en", "kn"] = "en"


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    corpus_sections: int
    acts_loaded: List[str]
    retrieval_methods: List[str]
    multilingual_enabled: bool
    llm_status: Dict[str, Any]
    summarization_models: Dict[str, str]
