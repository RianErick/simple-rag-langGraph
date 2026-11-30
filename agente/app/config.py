"""Configuração lida do ambiente (12-factor). Nada de segredo no código."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://suporte:suporte@localhost:5442/suporte")
MCP_URL = os.getenv("MCP_URL", "http://localhost:8085/mcp")
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "troque-este-token")

# Provedor trocável por variável: "google_genai:gemini-3.1-flash-lite", "openai:gpt-4.1-mini",
# "anthropic:claude-haiku-5-5", "groq:qwen/qwen3-32b", "azure_openai:<deployment>"...
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.1-flash-lite")

BASE_CONHECIMENTO = Path(os.getenv("BASE_CONHECIMENTO", RAIZ.parent / "base-conhecimento"))
SKILLS_DIR = RAIZ / "skills"

MODELO_EMBEDDING = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # 384 dimensões, multilíngue
MODELO_RERANKER = "BAAI/bge-reranker-v2-m3-int8"                                 # cross-encoder multilíngue
DIM_EMBEDDING = 384

RECURSION_LIMIT = 12   # teto de passos do grafo: corta loop infinito LLM <-> tools
