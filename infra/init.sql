-- Executado uma vez, na criação do banco.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS app;   -- dono: backend Java (usuários, registros, auditoria)
CREATE SCHEMA IF NOT EXISTS rag;   -- dono: agente Python (chunks da base de conhecimento)
-- A memória do LangGraph (checkpoints) fica no schema public, criada pelo próprio checkpointer.
