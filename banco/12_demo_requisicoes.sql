INSERT INTO requisicao_titular
    (empresa_id, direito_id, titular_ref, descricao,
     data_requisicao, prazo_dias, status, concluida_em)
SELECT e.id, v.direito_id, v.ref, v.descricao,
       CURRENT_DATE - v.dias_atras, 15, v.status,
       CASE WHEN v.status = 'concluida' THEN CURRENT_DATE - v.dias_atras + 5 END
FROM empresa e
CROSS JOIN (VALUES
    (2, 'Titular fictício 001', 'Pedido de acesso aos dados cadastrais', 20, 'aberta'),
    (3, 'Titular fictício 002', 'Correção de endereço', 4, 'em_andamento'),
    (9, 'Titular fictício 003', 'Revogação do consentimento para ofertas', 12, 'concluida')
) AS v(direito_id, ref, descricao, dias_atras, status)
WHERE e.nome = 'Empresa Demo (fictícia)'
  AND NOT EXISTS (
      SELECT 1 FROM requisicao_titular r
      WHERE r.empresa_id = e.id AND r.titular_ref = v.ref
  );