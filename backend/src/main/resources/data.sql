INSERT INTO app.usuario (id, nome, admin, token) VALUES
    (1, 'Ana',   TRUE,  'token-ana'),
    (2, 'Bruno', FALSE, 'token-bruno')
ON CONFLICT (id) DO NOTHING;

INSERT INTO app.registro (id, nome, descricao) VALUES
    (101, 'Contrato Alfa',   'Contrato de fornecimento de papel'),
    (102, 'Contrato Beta',   'Contrato de manutenção predial'),
    (103, 'Projeto Gama',    'Projeto piloto de automação'),
    (104, 'Relatório Delta', 'Relatório trimestral de custos'),
    (105, 'Projeto Épsilon', 'Projeto de migração para a nuvem')
ON CONFLICT (id) DO NOTHING;
