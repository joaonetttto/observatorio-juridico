CREATE TABLE IF NOT EXISTS empresa (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(200) NOT NULL,
    setor VARCHAR(100),
    criada_em TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS base_legal (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(200) NOT NULL UNIQUE
);

INSERT INTO base_legal (nome) VALUES
    ('Consentimento'),
    ('Cumprimento de obrigação legal ou regulatória'),
    ('Execução de políticas públicas'),
    ('Estudos por órgão de pesquisa'),
    ('Execução de contrato ou procedimentos preliminares'),
    ('Exercício regular de direitos em processo'),
    ('Proteção da vida ou da incolumidade física'),
    ('Tutela da saúde'),
    ('Legítimo interesse'),
    ('Proteção do crédito')
ON CONFLICT (nome) DO NOTHING;

CREATE TABLE IF NOT EXISTS tratamento (
    id SERIAL PRIMARY KEY,
    empresa_id INTEGER NOT NULL REFERENCES empresa(id),
    nome VARCHAR(200) NOT NULL,
    finalidade TEXT NOT NULL,
    base_legal_id INTEGER NOT NULL REFERENCES base_legal(id),
    categorias_dados TEXT,
    dados_sensiveis BOOLEAN NOT NULL DEFAULT FALSE,
    compartilha_com_terceiros BOOLEAN NOT NULL DEFAULT FALSE,
    prazo_retencao VARCHAR(100),
    tema_juridico VARCHAR(60),
    criado_em TIMESTAMP NOT NULL DEFAULT NOW()
);