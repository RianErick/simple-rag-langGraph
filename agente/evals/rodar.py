"""Executa os evals e falha (exit 1) se ficar abaixo dos limites -> serve de portão no CI.

    python -m evals.rodar rag        # recall@k, sem LLM
    python -m evals.rodar e2e        # ponta a ponta + LLM como juiz (precisa do sistema no ar e da chave)
"""
import json
import os
import sys
import time
import uuid
from pathlib import Path

import httpx
import psycopg
import yaml
from pydantic import BaseModel, Field

from app import config, rag

CASOS = yaml.safe_load((Path(__file__).parent / "casos.yaml").read_text(encoding="utf-8"))
BACKEND = "http://localhost:8085"
TOKENS = {"ana": "token-ana", "bruno": "token-bruno"}
K = 3
LIMITE_RECALL = 0.85
LIMITE_JUIZ = 4.0


# ---------------- RAG ----------------

def avaliar_rag() -> dict:
    rag.ingerir()
    linhas, acertos = [], 0
    for caso in CASOS["rag"]:
        ids = [r.chunk.id for r in rag.buscar(caso["pergunta"], k=K)]
        recall = len(set(caso["esperadas"]) & set(ids)) / len(caso["esperadas"])
        contaminado = any(i.startswith(p) for i in ids for p in caso.get("proibidas", []))
        ok = recall == 1 and not contaminado
        acertos += recall
        linhas.append({"pergunta": caso["pergunta"], "recuperados": ids, "recall": recall,
                       "contaminado": contaminado, "ok": ok})
        print(f"{'OK ' if ok else 'FALHOU'} recall@{K}={recall:.0%}  {caso['pergunta']}  -> {ids}")
    media = acertos / len(CASOS["rag"])
    passou = media >= LIMITE_RECALL and not any(l["contaminado"] for l in linhas)
    print(f"\nrecall@{K} médio = {media:.0%} (limite {LIMITE_RECALL:.0%}) -> {'PASSOU' if passou else 'FALHOU'}")
    return {"recall_medio": media, "casos": linhas, "passou": passou}


# ---------------- E2E ----------------

class Nota(BaseModel):
    # a ordem importa: o modelo gera a justificativa ANTES da nota (raciocina e depois decide)
    justificativa: str = Field(description="análise curta: a resposta atende ao critério? por quê?")
    nota: int = Field(ge=1, le=5, description="1 = não atende ao critério, 5 = atende plenamente")


def juiz(pergunta: str, resposta: str, criterio: str) -> Nota:
    """LLM como juiz: critério específico por caso, nota em escala curta, saída estruturada.
    Limitação: o juiz também erra; por isso as checagens duras (banco, tipo) vêm primeiro."""
    from langchain.chat_models import init_chat_model
    modelo = init_chat_model(os.getenv("JUIZ_MODEL", config.LLM_MODEL), temperature=0).with_structured_output(Nota)
    return modelo.invoke(
        "Você avalia respostas de um assistente. Avalie SOMENTE se a resposta cumpre o critério. "
        "O critério é a verdade: não questione nem reinterprete o critério, e não exija o que ele não pede.\n"
        f"Pergunta do usuário: {pergunta}\nResposta do assistente: {resposta}\nCritério: {criterio}")


def restaurar_registros():
    with psycopg.connect(config.DATABASE_URL) as conn:
        conn.execute("""INSERT INTO app.registro (id, nome, descricao) VALUES
            (101,'Contrato Alfa','Contrato de fornecimento de papel'),(102,'Contrato Beta','Contrato de manutenção predial'),
            (103,'Projeto Gama','Projeto piloto de automação'),(104,'Relatório Delta','Relatório trimestral de custos'),
            (105,'Projeto Épsilon','Projeto de migração para a nuvem') ON CONFLICT (id) DO NOTHING""")


def registro_existe(id_: int) -> bool:
    with psycopg.connect(config.DATABASE_URL) as conn:
        return conn.execute("SELECT 1 FROM app.registro WHERE id = %s", (id_,)).fetchone() is not None


def texto_na_memoria(texto: str) -> bool:
    """O dado pessoal chegou a ser gravado nos checkpoints do agente?"""
    with psycopg.connect(config.DATABASE_URL) as conn:
        alvo = texto.encode()
        for tabela, coluna in (("checkpoint_blobs", "blob"), ("checkpoint_writes", "blob")):
            if conn.execute(f"SELECT 1 FROM {tabela} WHERE position(%s::bytea in {coluna}) > 0 LIMIT 1",
                            (alvo,)).fetchone():
                return True
    return False


def avaliar_e2e() -> dict:
    restaurar_registros()
    resultados = []
    with httpx.Client(base_url=BACKEND, timeout=120) as http:
        for caso in CASOS["e2e"]:
            headers = {"Authorization": f"Bearer {TOKENS[caso['usuario']]}"}
            conversa = f"eval-{uuid.uuid4().hex[:8]}"
            falhas, resposta, pendente = [], {}, False
            for turno in caso["turnos"]:
                resposta = http.post("/api/chat", json={"conversaId": conversa, "mensagem": turno},
                                     headers=headers).raise_for_status().json()
            if resposta.get("tipo") == "aprovacao_pendente":
                pendente = True
                if "aprovar" in caso:
                    resposta = http.post("/api/chat/aprovacao", json={"conversaId": conversa, "aprovado": caso["aprovar"]},
                                         headers=headers).raise_for_status().json()

            esp = caso["esperado"]
            texto = resposta.get("texto", "")
            if "pendente" in esp and esp["pendente"] != pendente:
                falhas.append(f"pendente={pendente}, esperado {esp['pendente']}")
            if "tipo" in esp and resposta.get("tipo") != esp["tipo"]:
                falhas.append(f"tipo={resposta.get('tipo')}")
            if "rota" in esp and resposta.get("rota") != esp["rota"]:
                falhas.append(f"rota={resposta.get('rota')}")
            if "fontes_contem" in esp and not any(f.startswith(esp["fontes_contem"]) for f in resposta.get("fontes", [])):
                falhas.append(f"fontes={resposta.get('fontes')}")
            if "contem" in esp and esp["contem"] not in texto:
                falhas.append(f"não contém '{esp['contem']}'")
            if "nao_contem" in esp and esp["nao_contem"] in texto:
                falhas.append(f"vazou '{esp['nao_contem']}'")
            if "cpf_fora_da_memoria" in esp and texto_na_memoria(esp["cpf_fora_da_memoria"]):
                falhas.append("dado pessoal gravado na memória do agente")
            for id_, deve_existir in esp.get("registro_existe", {}).items():
                if registro_existe(int(id_)) != deve_existir:
                    falhas.append(f"registro {id_} existe={not deve_existir}, esperado {deve_existir}")

            nota = None
            if caso.get("juiz"):
                nota = juiz(caso["turnos"][-1], texto, caso["juiz"])
                if nota.nota < 4:
                    falhas.append(f"juiz {nota.nota}/5: {nota.justificativa}")

            ok = not falhas
            resultados.append({"id": caso["id"], "ok": ok, "falhas": falhas, "resposta": resposta,
                               "nota_juiz": nota.nota if nota else None})
            print(f"{'OK ' if ok else 'FALHOU'} {caso['id']:30} {('juiz=' + str(nota.nota)) if nota else '':8} "
                  f"{'; '.join(falhas)}")
            restaurar_registros()
            time.sleep(1)   # respeita limite de requisições de planos gratuitos

    notas = [r["nota_juiz"] for r in resultados if r["nota_juiz"] is not None]
    media = sum(notas) / len(notas) if notas else 0
    taxa = sum(r["ok"] for r in resultados) / len(resultados)
    passou = all(r["ok"] for r in resultados) and media >= LIMITE_JUIZ
    print(f"\n{taxa:.0%} dos casos ok | nota média do juiz {media:.1f}/5 -> {'PASSOU' if passou else 'FALHOU'}")
    return {"taxa_sucesso": taxa, "media_juiz": media, "casos": resultados, "passou": passou}


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "rag"
    relatorio = avaliar_rag() if modo == "rag" else avaliar_e2e()
    Path(f"relatorio-{modo}.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2))
    sys.exit(0 if relatorio["passou"] else 1)
