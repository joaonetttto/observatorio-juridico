CREATE TABLE IF NOT EXISTS direito_titular (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(200) NOT NULL UNIQUE
);

INSERT INTO direito_titular (nome) VALUES
    ('Confirmação da existência de tratamento'),
    ('Acesso aos dados'),
    ('Correção de dados incompletos, inexatos ou desatualizados'),
    ('Anonimização, bloqueio ou eliminação de dados desnecessários, excessivos ou tratados em desconformidade'),
    ('Portabilidade dos dados'),
    ('Eliminação dos dados tratados com consentimento'),
    ('Informação sobre o compartilhamento de dados'),
    ('Informação sobre a possibilidade de não fornecer consentimento'),
    ('Revogação do consentimento')
ON CONFLICT (nome) DO NOTHING;

CREATE TABLE IF NOT EXISTS requisicao_titular (
    id SERIAL PRIMARY KEY,
    empresa_id INTEGER NOT NULL REFERENCES empresa(id),
    direito_id INTEGER NOT NULL REFERENCES direito_titular(id),
    titular_ref VARCHAR(100) NOT NULL,
    descricao TEXT,
    data_requisicao DATE NOT NULL DEFAULT CURRENT_DATE,
    prazo_dias INTEGER NOT NULL DEFAULT 15,
    status VARCHAR(20) NOT NULL DEFAULT 'aberta',
    concluida_em DATE,
    CONSTRAINT status_valido CHECK (status IN ('aberta', 'em_andamento', 'concluida'))
);