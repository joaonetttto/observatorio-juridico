INSERT INTO empresa (nome, setor)
SELECT 'Empresa Demo (fictícia)', 'Serviços'
WHERE NOT EXISTS (SELECT 1 FROM empresa WHERE nome = 'Empresa Demo (fictícia)');

INSERT INTO tratamento
    (empresa_id, nome, finalidade, base_legal_id, categorias_dados,
     dados_sensiveis, compartilha_com_terceiros, prazo_retencao, tema_juridico)
SELECT e.id, v.nome, v.finalidade, v.base_legal_id, v.categorias,
       v.sensiveis, v.compartilha, v.retencao, v.tema
FROM empresa e
CROSS JOIN (VALUES
    ('Cadastro de clientes', 'Emitir notas fiscais e entregar pedidos', 5,
     'nome, CPF, endereço', false, true, NULL, 'Cadastro e crédito'),
    ('Análise de crédito', 'Avaliar o risco de vendas parceladas', 10,
     'nome, CPF, renda', false, true, '5 anos', 'Cadastro e crédito'),
    ('Programa de fidelidade', 'Enviar ofertas personalizadas', 1,
     'nome, e-mail, histórico de compras', false, false, '2 anos', 'Consumidor'),
    ('Registro de atendimentos de saúde', 'Acompanhar atendimentos realizados', 8,
     'nome, histórico de saúde', true, true, NULL, 'Saúde')
) AS v(nome, finalidade, base_legal_id, categorias, sensiveis, compartilha, retencao, tema)
WHERE e.nome = 'Empresa Demo (fictícia)'
  AND NOT EXISTS (
      SELECT 1 FROM tratamento t WHERE t.empresa_id = e.id AND t.nome = v.nome
  );