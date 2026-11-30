"""Tools do agente. Três origens: RAG (Postgres), MCP (backend Java) e skills (arquivos).

Ponto de segurança central: as tools MCP pedem usuarioId, mas a LLM NÃO vê esse parâmetro.
Ele vem do RunnableConfig, preenchido pela API com o usuário autenticado pelo backend.
Assim, uma injection não consegue agir "em nome" de outro usuário.
"""
import asyncio
import json
import re

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app import config, rag


# ---------- RAG ----------

@tool(response_format="content_and_artifact")
async def buscar_base_conhecimento(consulta: str) -> tuple[str, list[str]]:
    """Busca trechos das políticas e manuais internos (regras, perfis de acesso, LGPD, FAQ).
    Use para responder dúvidas sobre regras e procedimentos."""
    resultados = await asyncio.to_thread(rag.buscar, consulta)
    # content vai para a LLM; artifact (ids) fica para a guarda de saída validar as citações
    return rag.formatar_para_llm(resultados), [r.chunk.id for r in resultados]


# ---------- MCP (backend Java) ----------

async def _chamar_mcp(nome: str, argumentos: dict) -> str:
    """Uma sessão por chamada: simples e sem estado. Em produção: sessão reaproveitada/pool."""
    async with streamablehttp_client(config.MCP_URL, headers={"X-Service-Token": config.SERVICE_TOKEN},
                                     timeout=10) as (leitura, escrita, _):
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resultado = await sessao.call_tool(nome, argumentos)
            texto = "\n".join(c.text for c in resultado.content if hasattr(c, "text"))
            return f"ERRO: {texto}" if resultado.isError else texto


def _usuario_id(cfg: RunnableConfig) -> int:
    return int(cfg["configurable"]["usuario_id"])


@tool
async def buscar_registros(termo: str) -> str:
    """Busca registros pelo id numérico ou por parte do nome."""
    return await _chamar_mcp("buscar_registros", {"termo": termo})


@tool
async def verificar_exclusao(registro_id: int, config: RunnableConfig) -> str:
    """Verifica, sem alterar nada, se o usuário atual pode excluir o registro."""
    return await _chamar_mcp("verificar_exclusao", {"usuarioId": _usuario_id(config), "registroId": registro_id})


@tool
async def excluir_registro(registro_id: int, config: RunnableConfig) -> str:
    """Exclui um registro. Ação sensível: o sistema pede confirmação humana antes de executar."""
    return await _chamar_mcp("excluir_registro", {"usuarioId": _usuario_id(config), "registroId": registro_id})


# ---------- Skills (carregadas sob demanda) ----------

def indice_skills() -> str:
    """Só nome + descrição entram no prompt (barato). O corpo é carregado quando a LLM pedir."""
    linhas = []
    for arq in sorted(config.SKILLS_DIR.glob("*/SKILL.md")):
        meta = dict(re.findall(r"^(name|description): (.+)$", arq.read_text(encoding="utf-8"), re.M))
        linhas.append(f"- {meta['name']}: {meta['description']}")
    return "\n".join(linhas)


@tool
def carregar_skill(nome: str) -> str:
    """Carrega o procedimento completo de uma skill pelo nome (veja a lista de skills no prompt)."""
    if not re.fullmatch(r"[a-z0-9-]+", nome):   # bloqueia path traversal (../../etc/passwd)
        return "Nome de skill inválido."
    arq = config.SKILLS_DIR / nome / "SKILL.md"
    if not arq.exists():
        return f"Skill '{nome}' não existe."
    return arq.read_text(encoding="utf-8").split("---", 2)[-1].strip()


# ---------- Menor privilégio: cada agente só vê o que precisa ----------

TOOLS_CONHECIMENTO = [buscar_base_conhecimento]
TOOLS_ACOES = [buscar_registros, verificar_exclusao, excluir_registro, carregar_skill, buscar_base_conhecimento]
TODAS = {t.name: t for t in TOOLS_ACOES}

# Tool sensível -> tool de pré-checagem determinística (roda ANTES de pedir aprovação humana)
SENSIVEIS = {"excluir_registro": "verificar_exclusao"}


def resultado_permitido(texto: str) -> bool:
    try:
        return bool(json.loads(texto).get("permitido"))
    except (json.JSONDecodeError, AttributeError):
        return False
