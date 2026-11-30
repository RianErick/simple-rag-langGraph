# Assistente de Registros (estudo: agentes, MCP, RAG, guardrails, evals)

Usuários: **Ana** (admin, `token-ana`) e **Bruno** (comum, `token-bruno`).
Regra: **só administrador exclui registro**. Ela está escrita no documento `base-conhecimento/politica-exclusao.md`
(a LLM usa para EXPLICAR) e no código `RegistroService.java` (quem FAZ CUMPRIR).

## Fluxo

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

## Rodar

```bash
cp .env.example .env            # coloque a chave do LLM
docker compose up -d --build --wait
# http://localhost:8085
```

## Testes e evals

```bash
mvn -f backend/pom.xml test                      # regra, idempotência, LGPD (precisa do Postgres)
cd agente && pytest -q tests                     # guardrails (sem LLM)
python -m evals.rodar rag                        # recall@3 (sem LLM)
python -m evals.rodar e2e                        # 10 casos ponta a ponta + LLM como juiz
```

CI (`.github/workflows/ci.yml`): o job 1 roda sempre; o job 2 (LLM) só se houver chave nos secrets.

## O que ficou de fora (discutir na entrevista)

- **Assíncrono com Kafka**: `POST` devolve 202 + id, o agente consome `mensagens`, publica em `respostas`,
  o backend empurra via SSE. Chave da mensagem = conversa (ordem por conversa); idempotência por id da mensagem.
- **Auth real**: JWT do IdP (Keycloak/Entra ID) no front; entre serviços, mTLS ou OAuth client credentials / token exchange.
- **Azure**: Azure OpenAI (LLM), AI Search (busca híbrida + semantic ranker), AKS/Container Apps, Key Vault.
