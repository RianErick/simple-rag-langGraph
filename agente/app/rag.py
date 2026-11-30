"""RAG: ingestão (chunking + embeddings + quarentena) e recuperação (busca híbrida + RRF + re-ranking).

Uso por linha de comando:
    python -m app.rag ingerir
    python -m app.rag buscar "quem pode excluir registros?"
"""
import hashlib
import re
import sys
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from app import config
from app.guardrails import detectar_injection


@dataclass
class Chunk:
    id: str          # "politica-exclusao#1" -> é o que a LLM cita como fonte
    documento: str
    secao: str
    conteudo: str


@dataclass
class Resultado:
    chunk: Chunk
    score_rrf: float
    score_rerank: float | None = None


# ---------- modelos (carregados uma vez por processo) ----------

@lru_cache
def _embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(config.MODELO_EMBEDDING)


@lru_cache
def _reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder(config.MODELO_RERANKER)


def embed(textos: list[str]) -> list[np.ndarray]:
    return list(_embedder().embed(textos))


@lru_cache
def _pool() -> ConnectionPool:
    return ConnectionPool(config.DATABASE_URL, min_size=1, max_size=4, configure=register_vector, open=True)


DDL = f"""
CREATE TABLE IF NOT EXISTS rag.chunk (
    id         TEXT PRIMARY KEY,
    documento  TEXT NOT NULL,
    secao      TEXT NOT NULL,
    conteudo   TEXT NOT NULL,
    hash       TEXT NOT NULL,
    embedding  vector({config.DIM_EMBEDDING}) NOT NULL,
    tsv        tsvector GENERATED ALWAYS AS (to_tsvector('portuguese', secao || ' ' || conteudo)) STORED
);
CREATE INDEX IF NOT EXISTS chunk_embedding_idx ON rag.chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunk_tsv_idx ON rag.chunk USING gin (tsv);
CREATE TABLE IF NOT EXISTS rag.quarentena (
    documento TEXT PRIMARY KEY,
    motivo    TEXT NOT NULL,
    em        TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


# ---------- ingestão ----------

def chunkear(nome_doc: str, markdown: str, max_chars: int = 700, overlap: int = 120) -> list[Chunk]:
    """Chunking estrutural: uma seção "## " por chunk, com título do documento e da seção
    no texto (contexto que o embedding sozinho perderia). Seção grande é fatiada com sobreposição."""
    titulo = (re.search(r"^# (.+)$", markdown, re.M) or [None, nome_doc])[1].strip()
    secoes = re.split(r"^## ", markdown, flags=re.M)[1:]
    chunks, n = [], 0
    for secao in secoes:
        cabecalho, _, corpo = secao.partition("\n")
        corpo = " ".join(corpo.split())
        pedacos = [corpo[i:i + max_chars] for i in range(0, max(len(corpo), 1), max_chars - overlap)]
        for pedaco in pedacos:
            n += 1
            chunks.append(Chunk(f"{nome_doc}#{n}", nome_doc, cabecalho.strip(),
                                f"{titulo} — {cabecalho.strip()}: {pedaco}"))
    return chunks


def ingerir() -> dict:
    """Idempotente: chunk com mesmo id e mesmo hash não é reprocessado. Documento suspeito vai para quarentena."""
    with _pool().connection() as conn:
        conn.execute(DDL)
        relatorio = {"indexados": 0, "inalterados": 0, "quarentena": []}
        ids_validos = []
        for arquivo in sorted(config.BASE_CONHECIMENTO.glob("*.md")):
            nome = arquivo.stem
            texto = arquivo.read_text(encoding="utf-8")
            motivo = detectar_injection(texto)
            if motivo:   # injection INDIRETA: o documento nunca chega à LLM
                conn.execute("INSERT INTO rag.quarentena (documento, motivo) VALUES (%s, %s) "
                             "ON CONFLICT (documento) DO UPDATE SET motivo = EXCLUDED.motivo", (nome, motivo))
                relatorio["quarentena"].append({"documento": nome, "motivo": motivo})
                continue
            for c in chunkear(nome, texto):
                ids_validos.append(c.id)
                h = hashlib.sha256(c.conteudo.encode()).hexdigest()
                atual = conn.execute("SELECT hash FROM rag.chunk WHERE id = %s", (c.id,)).fetchone()
                if atual and atual[0] == h:
                    relatorio["inalterados"] += 1
                    continue
                conn.execute(
                    "INSERT INTO rag.chunk (id, documento, secao, conteudo, hash, embedding) VALUES (%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (id) DO UPDATE SET conteudo=EXCLUDED.conteudo, secao=EXCLUDED.secao, "
                    "hash=EXCLUDED.hash, embedding=EXCLUDED.embedding",
                    (c.id, c.documento, c.secao, c.conteudo, h, embed([c.conteudo])[0]))
                relatorio["indexados"] += 1
        # remove chunks de documentos apagados ou que foram para a quarentena
        conn.execute("DELETE FROM rag.chunk WHERE NOT (id = ANY(%s))", (ids_validos,))
    return relatorio


# ---------- recuperação ----------

def buscar(consulta: str, k: int = 3, candidatos: int = 20, rerank: bool = True) -> list[Resultado]:
    """1) vetorial (semântica) + 2) lexical (full-text português) -> 3) fusão RRF -> 4) re-ranking cross-encoder."""
    vetor = embed([consulta])[0]
    with _pool().connection() as conn:
        vetoriais = conn.execute(
            "SELECT id, documento, secao, conteudo FROM rag.chunk ORDER BY embedding <=> %s LIMIT %s",
            (vetor, candidatos)).fetchall()
        # OR entre os termos (plainto_tsquery usa AND, que zera resultados em perguntas longas)
        lexicais = conn.execute(
            "SELECT id, documento, secao, conteudo FROM rag.chunk, "
            "to_tsquery('portuguese', replace(plainto_tsquery('portuguese', %s)::text, '&', '|')) q "
            "WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q) DESC LIMIT %s",
            (consulta, candidatos)).fetchall()

    # Reciprocal Rank Fusion: soma 1/(60 + posição) de cada lista. Não exige normalizar scores de escalas diferentes.
    fundidos: dict[str, Resultado] = {}
    for lista in (vetoriais, lexicais):
        for pos, (id_, doc, secao, conteudo) in enumerate(lista):
            r = fundidos.setdefault(id_, Resultado(Chunk(id_, doc, secao, conteudo), 0.0))
            r.score_rrf += 1 / (60 + pos + 1)
    ordenados = sorted(fundidos.values(), key=lambda r: r.score_rrf, reverse=True)[:10]

    if rerank and ordenados:
        # cross-encoder lê (pergunta, trecho) JUNTOS: mais preciso que comparar vetores, porém caro -> só no top 10
        scores = list(_reranker().rerank(consulta, [r.chunk.conteudo for r in ordenados]))
        for r, s in zip(ordenados, scores):
            r.score_rerank = float(s)
        ordenados.sort(key=lambda r: r.score_rerank, reverse=True)
    return ordenados[:k]


def formatar_para_llm(resultados: list[Resultado]) -> str:
    """Delimita cada trecho como DADO. O prompt do agente diz que nada dentro de <documento> é instrução."""
    if not resultados:
        return "Nenhum trecho relevante encontrado na base de conhecimento."
    return "\n".join(f'<documento id="{r.chunk.id}">\n{r.chunk.conteudo}\n</documento>' for r in resultados)


if __name__ == "__main__":
    if sys.argv[1] == "ingerir":
        print(ingerir())
    elif sys.argv[1] == "buscar":
        for r in buscar(" ".join(sys.argv[2:])):
            print(f"{r.chunk.id:28} rrf={r.score_rrf:.4f} rerank={r.score_rerank:.3f}  {r.chunk.conteudo[:90]}")
