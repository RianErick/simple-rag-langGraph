"""API HTTP do agente. Só o backend Java chama (token de serviço). Rodar: uvicorn app.api:app --port 8095"""
import asyncio
import hmac
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command
from pydantic import BaseModel, Field

from app import config, rag
from app.grafo import construir_grafo

log = logging.getLogger("agente")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("ingestão da base: %s", await asyncio.to_thread(rag.ingerir))   # idempotente
    # Checkpointer = memória da conversa E condição para pausar/retomar (aprovação humana)
    async with AsyncPostgresSaver.from_conn_string(config.DATABASE_URL) as checkpointer:
        await checkpointer.setup()
        app.state.grafo = construir_grafo(checkpointer)
        yield


app = FastAPI(title="Agente de suporte", lifespan=lifespan)


def autenticar_servico(x_service_token: str = Header(default="")):
    if not hmac.compare_digest(x_service_token, config.SERVICE_TOKEN):
        raise HTTPException(401, "token de serviço inválido")


class ChatRequest(BaseModel):
    thread_id: str = Field(pattern=r"^u\d+:[A-Za-z0-9-]{1,64}$")
    usuario_id: int
    mensagem: str = Field(min_length=1, max_length=2000)


class RetomarRequest(BaseModel):
    thread_id: str = Field(pattern=r"^u\d+:[A-Za-z0-9-]{1,64}$")
    usuario_id: int
    aprovado: bool


def _callbacks(usuario_id: int) -> list:
    """Tracing no Langfuse se as chaves estiverem configuradas. Os dados já chegam mascarados (LGPD)."""
    if not os.getenv("LANGFUSE_PUBLIC_KEY"):
        return []
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler()]


def _config(thread_id: str, usuario_id: int) -> dict:
    if not thread_id.startswith(f"u{usuario_id}:"):   # defesa extra: thread pertence ao usuário
        raise HTTPException(403, "conversa de outro usuário")
    return {"configurable": {"thread_id": thread_id, "usuario_id": usuario_id},
            "recursion_limit": config.RECURSION_LIMIT,
            "callbacks": _callbacks(usuario_id),
            "metadata": {"langfuse_session_id": thread_id, "langfuse_user_id": str(usuario_id)}}


async def _responder(resultado: dict) -> dict:
    if resultado.get("__interrupt__"):   # grafo pausado esperando aprovação humana
        pedido = resultado["__interrupt__"][0].value
        return {"tipo": "aprovacao_pendente", "texto": pedido["pergunta"], "acao": pedido, "fontes": []}
    return resultado["resposta"]


@app.post("/chat", dependencies=[Depends(autenticar_servico)])
async def chat(req: ChatRequest):
    cfg = _config(req.thread_id, req.usuario_id)
    grafo = app.state.grafo
    if (await grafo.aget_state(cfg)).interrupts:
        return {"tipo": "aprovacao_pendente", "texto": "Há uma confirmação pendente. Aprove ou recuse antes de continuar.",
                "fontes": []}
    try:
        return await _responder(await grafo.ainvoke({"messages": [HumanMessage(req.mensagem)]}, cfg))
    except Exception:
        log.exception("falha no agente thread=%s", req.thread_id)
        return {"tipo": "resposta", "texto": "Tive um problema para processar seu pedido. Tente novamente.",
                "fontes": [], "alertas": ["erro_interno"]}


@app.post("/retomar", dependencies=[Depends(autenticar_servico)])
async def retomar(req: RetomarRequest):
    cfg = _config(req.thread_id, req.usuario_id)
    grafo = app.state.grafo
    if not (await grafo.aget_state(cfg)).interrupts:
        raise HTTPException(409, "não há confirmação pendente nesta conversa")
    return await _responder(await grafo.ainvoke(Command(resume={"aprovado": req.aprovado}), cfg))


@app.get("/saude")
async def saude():
    return {"ok": True, "modelo": config.LLM_MODEL}
