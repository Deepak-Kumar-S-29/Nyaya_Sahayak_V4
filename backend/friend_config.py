"""Centralized configuration for Nyaya Sahayak."""

from pathlib import Path
from typing import Dict, Any, List
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Nyaya Sahayak"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Paths
    DATA_DIR: Path = PROJECT_ROOT / "data"
    RAW_DATA_DIR: Path = PROJECT_ROOT / "data" / "raw"
    PROCESSED_DATA_DIR: Path = PROJECT_ROOT / "data" / "processed"
    INDEXES_DIR: Path = PROJECT_ROOT / "data" / "indexes"
    EVALUATION_DIR: Path = PROJECT_ROOT / "evaluation"
    DATABASE_PATH: str = str(PROJECT_ROOT / "data" / "nyaya_sahayak.db")

    # Retrieval & Embeddings
    ENGLISH_EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    MULTILINGUAL_EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    RETRIEVAL_TOP_K: int = 5
    HYBRID_RRF_K: int = 60
    RELEVANCE_SCORE_THRESHOLD: float = 0.22

    # LLM Provider
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3.5:4b"
    LLM_TEMPERATURE: float = 0.15
    LLM_TIMEOUT_SECONDS: int = 120

    # OpenAI-compatible fallback provider
    OPENAI_API_BASE: str = "https://api.openai.com/v1"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Summarisation Models
    SUMMARIZATION_T5_MODEL: str = "google/flan-t5-base"
    SUMMARIZATION_BART_MODEL: str = "facebook/bart-large-cnn"
    SUMMARIZATION_DEFAULT_ABSTRACTIVE: str = "t5"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def processed_corpus_path(self) -> Path:
        return self.PROCESSED_DATA_DIR / "legal_sections.json"

    @property
    def inverted_index_path(self) -> Path:
        return self.INDEXES_DIR / "inverted_index.json"

    @property
    def bm25_index_dir(self) -> Path:
        return self.INDEXES_DIR / "bm25"

    @property
    def tfidf_index_dir(self) -> Path:
        return self.INDEXES_DIR / "tfidf"

    @property
    def faiss_index_dir(self) -> Path:
        return self.INDEXES_DIR / "faiss"


# Official metadata registry for the three target Acts
ACT_REGISTRY: Dict[str, Dict[str, Any]] = {
    "BNS_2023": {
        "act_id": "BNS_2023",
        "act_name": "Bharatiya Nyaya Sanhita, 2023",
        "short_name": "BNS",
        "act_number": "No. 45 of 2023",
        "assent_date": "2023-12-25",
        "effective_date": "2024-07-01",
        "effective_date_notes": (
            "Enforced w.e.f. 1 July 2024 vide MHA Notification S.O. 850(E) dated 23 February 2024, "
            "except sub-section (2) of section 106 which has not been brought into force. "
            "Replaces the Indian Penal Code, 1860 (Act No. 45 of 1860) prospectively subject to savings under section 358."
        ),
        "law_type": "substantive",
        "replaces": "Indian Penal Code, 1860 (IPC)",
        "savings_section": "358",
        "expected_sections": 358,
        "pdf_relpath": "bns/BNS_2023.pdf",
        "source": "The Gazette of India Extraordinary (Act No. 45 of 2023) / India Code",
        "source_url": "https://egazette.gov.in/WriteReadData/2023/250883.pdf",
        "document_version": "Gazette of India Extraordinary, Part II, Sec. 1, 25 Dec 2023 (No. 45 of 2023)",
    },
    "BNSS_2023": {
        "act_id": "BNSS_2023",
        "act_name": "Bharatiya Nagarik Suraksha Sanhita, 2023",
        "short_name": "BNSS",
        "act_number": "No. 46 of 2023",
        "assent_date": "2023-12-25",
        "effective_date": "2024-07-01",
        "effective_date_notes": (
            "Enforced w.e.f. 1 July 2024 vide MHA Notification S.O. 848(E) dated 23 February 2024 "
            "(except entry relating to section 106(2) of BNS in the First Schedule). "
            "Replaces the Code of Criminal Procedure, 1973 (CrPC) subject to repeal and savings under section 531."
        ),
        "law_type": "procedural",
        "replaces": "Code of Criminal Procedure, 1973 (CrPC)",
        "savings_section": "531",
        "expected_sections": 531,
        "pdf_relpath": "bnss/BNSS_2023.pdf",
        "source": "The Gazette of India Extraordinary (Act No. 46 of 2023) / India Code",
        "source_url": "https://egazette.gov.in/WriteReadData/2023/250884.pdf",
        "document_version": "Gazette of India Extraordinary, Part II, Sec. 1, 25 Dec 2023 (No. 46 of 2023)",
    },
    "CPA_2019": {
        "act_id": "CPA_2019",
        "act_name": "Consumer Protection Act, 2019",
        "short_name": "CPA",
        "act_number": "No. 35 of 2019",
        "assent_date": "2019-08-09",
        "effective_date": "2020-07-20",
        "effective_date_notes": (
            "Core provisions enforced w.e.f. 20 July 2020 vide Notification S.O. 2351(E) dated 15 July 2020; "
            "CCPA and e-commerce related provisions enforced w.e.f. 24 July 2020 vide Notification S.O. 2421(E). "
            "Repeals the Consumer Protection Act, 1986 subject to savings under section 107."
        ),
        "law_type": "substantive_and_procedural",
        "replaces": "Consumer Protection Act, 1986",
        "savings_section": "107",
        "expected_sections": 107,
        "pdf_relpath": "consumer_protection/CPA_2019.pdf",
        "source": "The Gazette of India Extraordinary (Act No. 35 of 2019) / India Code",
        "source_url": "https://egazette.gov.in/WriteReadData/2019/210422.pdf",
        "document_version": "Gazette of India Extraordinary, Part II, Sec. 1, 9 Aug 2019 (No. 35 of 2019)",
    },
}


settings = Settings()
