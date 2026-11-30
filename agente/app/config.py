"""Configuração lida do ambiente (12-factor). Nada de segredo no código."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://suporte:suporte@localhost:5442/suporte")
MCP_URL = os.getenv("MCP_URL", "http://localhost:8085/mcp")
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "troque-este-token")

# ---------- LLM (tudo vem do .env) ----------
# Provedor trocável por variável: "google_genai:gemini-3.1-flash-lite", "openai:gpt-4.1-mini",
# "anthropic:claude-haiku-5-5", "groq:qwen/qwen3-32b", "azure_openai:<deployment>"...
# A chave do provedor (GOOGLE_API_KEY, OPENAI_API_KEY...) é lida direto pela biblioteca do provedor.
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.1-flash-lite")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))
JUIZ_MODEL = os.getenv("JUIZ_MODEL", LLM_MODEL)                 # juiz dos evals: de preferência mais forte que o agente
RECURSION_LIMIT = int(os.getenv("RECURSION_LIMIT", "12"))       # teto de passos do grafo: corta loop LLM <-> tools

BASE_CONHECIMENTO = Path(os.getenv("BASE_CONHECIMENTO", RAIZ.parent / "base-conhecimento"))
SKILLS_DIR = RAIZ / "skills"

# ---------- modelos do RAG (locais, via FastEmbed) ----------
MODELO_EMBEDDING = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
DIM_EMBEDDING = int(os.getenv("EMBEDDING_DIM", "384"))          # precisa bater com o modelo de embedding
MODELO_RERANKER = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3-int8")
