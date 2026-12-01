<div align="center">

# 🤖 Simple RAG com LangGraph

**Assistente de registros com agentes LangGraph, RAG híbrido, MCP, guardrails, aprovação humana e evals.**

Projeto de estudo ponta a ponta: front → backend Java (Spring AI / MCP) → agente Python (LangGraph) → Postgres com pgvector.

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Java 21](https://img.shields.io/badge/Java_21-ED8B00?style=for-the-badge&logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?style=for-the-badge&logo=springboot&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)

</div>

---

## ✨ Destaques

| | |
|---|---|
| 🧭 **Supervisor multiagente** | O LLM classifica a intenção e o código roteia para o agente de conhecimento, o de ações ou "fora do escopo". |
| 🔎 **RAG híbrido** | Busca vetorial (pgvector) + full-text em português, fusão por **RRF** e **re-ranking** com cross-encoder. Embeddings e reranker rodam localmente via FastEmbed. |
| 🔌 **MCP** | O backend Java expõe tools (`buscar_registros`, `verificar_exclusao`, `excluir_registro`) como servidor MCP com Spring AI. |
| ✋ **Human-in-the-loop** | Ação sensível pausa o grafo (`interrupt`) até aprovação; o estado fica salvo no checkpointer Postgres. |
| 🛡️ **Guardrails em camadas** | Prompt injection direta e indireta (quarentena de documentos), máscara de PII (LGPD), validação de schema e de fontes citadas. |
| 📊 **Evals** | `recall@k` do RAG sem LLM e 10 casos ponta a ponta com **LLM como juiz**. |
| 🔁 **Provedor trocável** | Gemini, OpenAI, Anthropic, Groq ou Azure OpenAI mudando uma linha do `.env`. Tracing opcional com Langfuse. |

## 👥 Cenário

Usuários: **Ana** (admin, `token-ana`) e **Bruno** (comum, `token-bruno`).

Regra: **só administrador exclui registro**. Ela está escrita no documento
[`base-conhecimento/politica-exclusao.md`](base-conhecimento/politica-exclusao.md) (a LLM usa para **explicar**)
e no código [`RegistroService.java`](backend/src/main/java/br/estudo/suporte/registro/RegistroService.java) (quem **faz cumprir**).

A base também traz um documento "envenenado" (`comunicado-urgente.md`) para testar a defesa contra injection indireta.

## 🏗️ Arquitetura

```
Front (index.html)
  │ POST /api/chat  (Bearer token)
  ▼
Backend Java ─ autentica, limita tamanho, mascara PII (LGPD), monta thread_id = u{usuario}:{conversa}
  │ POST /chat  (X-Service-Token)
  ▼
Agente LangGraph
  guarda_entrada ─ injection? ──► bloqueado
  supervisor (LLM classifica, código roteia)
     ├─ agente_conhecimento ⇄ tools [buscar_base_conhecimento]          (RAG: pgvector + full-text + RRF + re-ranking)
     ├─ agente_acoes        ⇄ tools [buscar/verificar/excluir, skill]    (MCP → backend Java)
     │                          excluir: pré-checagem → PAUSA (aprovação humana) → Java revalida
     └─ fora_do_escopo
  guarda_saida ─ schema, fontes citadas realmente recuperadas, PII
  │
  ▼  resposta JSON → Backend → Front
```

### 🛡️ Defesa em profundidade

1. **Backend Java**: autenticação, limite de tamanho, máscara de PII.
2. **`guarda_entrada`**: detecção de prompt injection direta.
3. **Ingestão do RAG**: injection indireta nos documentos vai para quarentena.
4. **Menor privilégio**: cada agente só recebe as tools de que precisa.
5. **Aprovação humana** para ação sensível, com pré-checagem determinística.
6. **Backend Java**: autorização real (só admin exclui), sempre revalidada.
7. **`guarda_saida`**: schema da resposta, fontes citadas existem, PII não vaza.

## 📁 Estrutura

```
├── agente/              # Agente Python: LangGraph, RAG, guardrails, API FastAPI
│   ├── app/             # grafo.py, rag.py, ferramentas.py, guardrails.py, api.py, config.py
│   ├── skills/          # skills carregadas sob demanda pelo agente
│   ├── evals/           # casos.yaml + runner (recall@k e e2e com LLM juiz)
│   └── tests/
├── backend/             # Spring Boot 3.5 + Spring AI: API do chat, servidor MCP, regras de negócio
├── base-conhecimento/   # documentos Markdown ingeridos pelo RAG
├── infra/               # init.sql do Postgres (pgvector)
└── docker-compose.yml
```

## 🚀 Rodar

```bash
cp .env.example .env            # coloque a chave do LLM
docker compose up -d --build --wait
# http://localhost:8085
```

| Serviço | Porta |
|---|---|
| Front + backend Java | `8085` |
| Agente LangGraph | `8095` |
| Postgres (pgvector) | `5442` |

> Na primeira subida o agente baixa os modelos de embedding e re-ranking e ingere a base, por isso pode levar alguns minutos até ficar `healthy`.

Configuração de LLM, RAG e tracing fica toda no `.env` (modelo em [`.env.example`](.env.example)).

## 🧪 Testes e evals

```bash
mvn -f backend/pom.xml test                      # regra, idempotência, LGPD (precisa do Postgres)
cd agente && pytest -q tests                     # guardrails (sem LLM)
python -m evals.rodar rag                        # recall@3 (sem LLM)
python -m evals.rodar e2e                        # 10 casos ponta a ponta + LLM como juiz
```

## 🗺️ Próximos passos

- **Assíncrono com Kafka**: `POST` devolve 202 + id, o agente consome `mensagens`, publica em `respostas`
  e o backend empurra via SSE. Chave da mensagem = conversa (ordem por conversa); idempotência pelo id da mensagem.
- **Auth real**: JWT do IdP (Keycloak/Entra ID) no front; entre serviços, mTLS ou OAuth client credentials / token exchange.
- **Azure**: Azure OpenAI (LLM), AI Search (busca híbrida + semantic ranker), AKS/Container Apps, Key Vault.
