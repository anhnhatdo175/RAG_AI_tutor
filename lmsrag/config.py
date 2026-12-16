"""Central configuration for the LMS adaptive-profile RAG pipeline (v2, real data only)."""
from pathlib import Path
import os

try:
    from dotenv import load_dotenv
    _root = Path(__file__).resolve().parent
    # Root .env takes precedence over lmsrag/.env (process env vars always win).
    load_dotenv(_root.parent / ".env")
    load_dotenv(_root / ".env")
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
RAW = ROOT / "data" / "raw"
ART = ROOT / "artifacts"
ART.mkdir(parents=True, exist_ok=True)

# ---- raw sources -----------------------------------------------------------
ASSISTMENTS_CSV = ROOT / "data" / "assistments" / "skill_builder_data.csv"
GSM8K_FILES = [RAW / "gsm8k_train.jsonl", RAW / "gsm8k_test.jsonl"]
MATH_FILES = [RAW / "math_test.jsonl"]
KHAN_DIR = ROOT / "data" / "khan"          # optional: drop Khan Academy exports here

# ---- artifacts ---------------------------------------------------------------
MAPPING_JSON = ART / "skill_mapping.json"
SKILL_CATALOG_JSON = ART / "skill_catalog.json"
CHUNKS_JSONL = ART / "corpus_chunks.jsonl"
EMB_NPY = ART / "chunk_embeddings.npy"
PROFILES_NPZ = ART / "profiles.npz"
RESULTS_JSON = ART / "results.json"

# ---- chunking (docx 2.3.1) ---------------------------------------------------
CHUNK_MAX_WORDS = 380       # ~512 tokens
CHUNK_OVERLAP_WORDS = 50

# ---- difficulty scale (Step 2) -----------------------------------------------
DIFFICULTY_LEVELS = (0.3, 0.6, 0.9)

# ---- profile (Step 3) --------------------------------------------------------
HALF_LIFE_OPPS = 8          # recency half-life, measured in opportunities on the skill
GAMMA = 0.7                 # weight of correctness vs. speed in w(t)
EMA_ALPHA = 0.25            # standalone FeedbackLoop fallback; artifact-backed app uses Layer 1's tuned alpha
MIN_SKILL_DOCS = 20         # a skill is "retrievable" only if the corpus has >= this many chunks
MIN_DOCS_PER_LEVEL = 3      # ...and >= this many at each difficulty level it exposes

# ---- recommender (layer 4) ---------------------------------------------------
ZPD_DELTA = 0.10            # target stretch above current mastery
ZPD_SIGMA = 0.20
CF_NEIGHBOURS = 50
TARGET_SUCCESS = 0.70       # ZPD success target used by the evaluation
# Selected on ASSISTments validation (NDCG@5): semantic retrieval plus learner
# profile/ZPD and CF-predicted success alignment. The profile-vector contribution
# remains non-zero so online EMA mastery can affect retrieval.
RAG_SEMANTIC_WEIGHT = 0.35
RAG_PROFILE_WEIGHT = 0.65
# Validation-selected blend within the personalized Adaptive RAG signal:
# profile-vector/ZPD score vs. collaborative expected-success targeting.
RAG_PROFILE_VECTOR_BLEND = 0.25
# Zero disables confidence gating; validation selected the ungated profile/CF blend.
RAG_CONFIDENCE_TAU = 0.0
RANK_SEMANTIC_WEIGHT = 0.4
RANK_PROFILE_WEIGHT = 0.3

# ---- grade metadata (docx 2.4.2: grade(d) = target_grade) ---------------------------------------------------------
# ASSUMPTION - please confirm: none of the corpora carries a school grade, so `grade` is an ordinal band derived from the
# source and (for MATH) the difficulty level.  A record may override it with its own "grade" field (e.g. Khan jsonl).
GRADE_BANDS = ("primary_lower_secondary", "lower_secondary", "lower_upper_secondary", "upper_secondary")
GRADE_GSM8K = "primary_lower_secondary"                      # grade-school word problems
GRADE_BY_MATH_LEVEL = {1: "lower_secondary", 2: "lower_secondary", 3: "lower_upper_secondary",
                       4: "upper_secondary", 5: "upper_secondary"}
GRADE_DEFAULT = "lower_secondary"                            # Khan / lessons without an explicit grade
SUBJECT_DEFAULT = "Mathematics"                              # all bundled exercise corpora are math-focused

# ---- Layer 5 LLM ------------------------------------------------------------
LLM_BACKEND = os.environ.get("LLM_BACKEND", "ollama").lower()
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "qwen3:8b")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_CONTEXT_LENGTH = int(os.environ.get("OLLAMA_CONTEXT_LENGTH", "4096"))
OLLAMA_MAX_NEW_TOKENS = int(os.environ.get("OLLAMA_MAX_NEW_TOKENS", "512"))
TRANSFORMERS_CONTEXT_LENGTH = int(os.environ.get("TRANSFORMERS_CONTEXT_LENGTH", "4096"))
TRANSFORMERS_MAX_NEW_TOKENS = int(os.environ.get("MAX_NEW_TOKENS", "256"))
GROQ_RATE_LIMIT = float(os.environ.get("GROQ_RATE_LIMIT", "2.1"))
GROQ_RETRY_ATTEMPTS = int(os.environ.get("GROQ_RETRY_ATTEMPTS", "5"))
# OpenRouter (LLM_BACKEND=openrouter; GENERATION_MODEL e.g. qwen/qwen3-32b). The key is read from the environment,
# which lmsrag/.env fills unless the variable is already set outside it.
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
# Service calls: providers allowed (comma-separated slugs), their quantization, cheapest first; empty = any.
OPENROUTER_PROVIDERS = os.environ.get("OPENROUTER_PROVIDERS", "deepinfra")
OPENROUTER_QUANTIZATIONS = os.environ.get("OPENROUTER_QUANTIZATIONS", "fp8")
OPENROUTER_MAX_NEW_TOKENS = int(os.environ.get("OPENROUTER_MAX_NEW_TOKENS", "1024"))
# Stop sending requests once this process has spent this much (USD); empty = no cap besides the key's own limit.
OPENROUTER_BUDGET_USD = os.environ.get("OPENROUTER_BUDGET_USD", "")
