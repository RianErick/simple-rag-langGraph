CREATE TABLE IF NOT EXISTS app.usuario (
    id     BIGINT PRIMARY KEY,
    nome   TEXT    NOT NULL,
    admin  BOOLEAN NOT NULL,
    token  TEXT    NOT NULL UNIQUE   -- DEMO: em produção seria um JWT emitido por um IdP (Keycloak, Entra ID)
);

CREATE TABLE IF NOT EXISTS app.registro (
    id        BIGINT PRIMARY KEY,
    nome      TEXT NOT NULL UNIQUE,
    descricao TEXT NOT NULL
);

-- Trilha de auditoria: quem tentou excluir o quê, e o resultado (governança).
CREATE TABLE IF NOT EXISTS app.auditoria (
    id          BIGSERIAL PRIMARY KEY,
    usuario_id  BIGINT      NOT NULL,
    acao        TEXT        NOT NULL,
    registro_id BIGINT      NOT NULL,
    resultado   TEXT        NOT NULL,
    origem      TEXT        NOT NULL,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);
