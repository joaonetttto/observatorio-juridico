import os

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal

load_dotenv()

app = FastAPI(title="Observatório Jurídico")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "ORIGENS_PERMITIDAS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)

def conectar():
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url, row_factory=dict_row)
    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        row_factory=dict_row,
    )


def consultar(sql, parametros=None):
    with conectar() as conexao:
        with conexao.cursor() as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchall()


@app.get("/saude")
def saude():
    return {"status": "ok"}


@app.get("/tribunais")
def processos_por_tribunal():
    return consultar(
        """
        SELECT t.sigla, COUNT(*) AS processos
        FROM processo p
        JOIN tribunal t ON t.id = p.tribunal_id
        GROUP BY t.sigla
        ORDER BY processos DESC
        """
    )


@app.get("/processos-por-ano")
def processos_por_ano():
    return consultar(
        """
        SELECT EXTRACT(YEAR FROM data_ajuizamento)::int AS ano, COUNT(*) AS quantidade
        FROM processo
        WHERE data_ajuizamento IS NOT NULL
        GROUP BY ano
        ORDER BY ano
        """
    )


@app.get("/assuntos-relacionados")
def assuntos_relacionados(limite: int = Query(10, ge=1, le=50)):
    return consultar(
        """
        SELECT COALESCE(a.nome, 'sem nome (código ' || a.codigo || ')') AS assunto,
               COUNT(*) AS quantidade
        FROM processo_assunto pa
        JOIN assunto a ON a.codigo = pa.assunto_codigo
        WHERE a.codigo <> 14206
        GROUP BY a.codigo, a.nome
        ORDER BY quantidade DESC
        LIMIT %s
        """,
        (limite,),
    )


@app.get("/classes")
def classes(limite: int = Query(10, ge=1, le=50)):
    return consultar(
        """
        SELECT classe, COUNT(*) AS quantidade
        FROM processo
        GROUP BY classe
        ORDER BY quantidade DESC
        LIMIT %s
        """,
        (limite,),
    )
    
@app.get("/coletas")
def coletas():
    return consultar(
        """
        SELECT DISTINCT ON (t.sigla)
               t.sigla,
               c.status,
               c.qtd_processos,
               (SELECT COUNT(*) FROM processo p WHERE p.tribunal_id = t.id) AS no_banco,
               to_char(c.iniciada_em, 'DD/MM/YYYY HH24:MI') AS iniciada_em
        FROM coleta c
        JOIN tribunal t ON t.id = c.tribunal_id
        ORDER BY t.sigla, c.iniciada_em DESC
        """
    )
    
@app.get("/acordaos-por-ano")
def acordaos_por_ano():
    return consultar(
        """
        SELECT EXTRACT(YEAR FROM data_decisao)::int AS ano, COUNT(*) AS quantidade
        FROM acordao
        WHERE relacao_lgpd = 'cita_lgpd' AND data_decisao IS NOT NULL
        GROUP BY ano
        ORDER BY ano
        """
    )


@app.get("/acordaos-recentes")
def acordaos_recentes():
    return consultar(
        """
        SELECT id_stj,
               orgao_julgador,
               classe,
               to_char(data_decisao, 'DD/MM/YYYY') AS data,
               left(regexp_replace(ementa, '\\s+', ' ', 'g'), 450) AS ementa
        FROM acordao
        WHERE relacao_lgpd = 'cita_lgpd'
        ORDER BY data_decisao DESC
        LIMIT 5
        """
    )
    
@app.get("/acordaos-por-tema")
def acordaos_por_tema():
    return consultar(
        """
        SELECT COALESCE(t.tema, 'Sem tema definido') AS tema, COUNT(*) AS quantidade
        FROM acordao a
        LEFT JOIN acordao_tema t ON t.id_stj = a.id_stj
        WHERE a.relacao_lgpd = 'cita_lgpd'
        GROUP BY COALESCE(t.tema, 'Sem tema definido')
        ORDER BY quantidade DESC
        """
    )
    
    
@app.get("/acordaos-busca")
def acordaos_busca(
    q: str = Query(..., min_length=2, max_length=100),
    limite: int = Query(10, ge=1, le=30),
):
    return consultar(
        """
        SELECT id_stj,
               orgao_julgador,
               classe,
               to_char(data_decisao, 'DD/MM/YYYY') AS data,
               ts_headline(
                   'portuguese',
                   regexp_replace(ementa, '\\s+', ' ', 'g'),
                   websearch_to_tsquery('portuguese', %s),
                   'MaxWords=45, MinWords=20, StartSel=<<, StopSel=>>'
               ) AS trecho
        FROM acordao
        WHERE relacao_lgpd = 'cita_lgpd'
          AND busca @@ websearch_to_tsquery('portuguese', %s)
        ORDER BY ts_rank(busca, websearch_to_tsquery('portuguese', %s)) DESC,
                 data_decisao DESC
        LIMIT %s
        """,
        (q, q, q, limite),
    )
    
    
@app.get("/resumo")
def resumo():
    return consultar(
        """
        SELECT
            (SELECT COUNT(*) FROM processo) AS processos,
            (SELECT COUNT(DISTINCT tribunal_id) FROM processo) AS tribunais,
            (SELECT COUNT(*) FROM acordao WHERE relacao_lgpd = 'cita_lgpd') AS acordaos,
            (SELECT to_char(MAX(iniciada_em), 'DD/MM/YYYY') FROM coleta) AS ultima_coleta
        """
    )[0]
    
    
def exigir_escrita():
    if os.getenv("PERMITIR_ESCRITA") != "1":
        raise HTTPException(status_code=403, detail="Escrita desativada neste ambiente")


class NovaEmpresa(BaseModel):
    nome: str = Field(min_length=2, max_length=200)
    setor: str | None = Field(default=None, max_length=100)


class NovoTratamento(BaseModel):
    nome: str = Field(min_length=2, max_length=200)
    finalidade: str = Field(min_length=3)
    base_legal_id: int
    categorias_dados: str | None = None
    dados_sensiveis: bool = False
    compartilha_com_terceiros: bool = False
    prazo_retencao: str | None = Field(default=None, max_length=100)
    tema_juridico: str | None = Field(default=None, max_length=60)


def pontuar_risco(tratamento):
    pontos = 0
    if tratamento["dados_sensiveis"]:
        pontos += 3
    if tratamento["compartilha_com_terceiros"]:
        pontos += 2
    if not tratamento["prazo_retencao"]:
        pontos += 1
    if pontos >= 5:
        nivel = "alto"
    elif pontos >= 3:
        nivel = "medio"
    else:
        nivel = "baixo"
    return pontos, nivel


@app.get("/bases-legais")
def bases_legais():
    return consultar("SELECT id, nome FROM base_legal ORDER BY id")


@app.get("/empresas")
def listar_empresas():
    return consultar("SELECT id, nome, setor FROM empresa ORDER BY id")


@app.post("/empresas", status_code=201)
def criar_empresa(empresa: NovaEmpresa):
    exigir_escrita()
    return consultar(
        "INSERT INTO empresa (nome, setor) VALUES (%s, %s) RETURNING id, nome, setor",
        (empresa.nome, empresa.setor),
    )[0]


@app.post("/empresas/{empresa_id}/tratamentos", status_code=201)
def criar_tratamento(empresa_id: int, tratamento: NovoTratamento):
    exigir_escrita()
    if not consultar("SELECT 1 FROM empresa WHERE id = %s", (empresa_id,)):
        raise HTTPException(status_code=404, detail="Empresa não encontrada")
    if not consultar("SELECT 1 FROM base_legal WHERE id = %s", (tratamento.base_legal_id,)):
        raise HTTPException(status_code=422, detail="Base legal inválida")
    return consultar(
        """
        INSERT INTO tratamento
            (empresa_id, nome, finalidade, base_legal_id, categorias_dados,
             dados_sensiveis, compartilha_com_terceiros, prazo_retencao, tema_juridico)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            empresa_id,
            tratamento.nome,
            tratamento.finalidade,
            tratamento.base_legal_id,
            tratamento.categorias_dados,
            tratamento.dados_sensiveis,
            tratamento.compartilha_com_terceiros,
            tratamento.prazo_retencao,
            tratamento.tema_juridico,
        ),
    )[0]


@app.get("/empresas/{empresa_id}/tratamentos")
def listar_tratamentos(empresa_id: int):
    linhas = consultar(
        """
        SELECT t.id, t.nome, t.finalidade, b.nome AS base_legal,
               t.categorias_dados, t.dados_sensiveis,
               t.compartilha_com_terceiros, t.prazo_retencao, t.tema_juridico
        FROM tratamento t
        JOIN base_legal b ON b.id = t.base_legal_id
        WHERE t.empresa_id = %s
        ORDER BY t.id
        """,
        (empresa_id,),
    )
    for linha in linhas:
        linha["risco_pontos"], linha["risco_nivel"] = pontuar_risco(linha)
    return linhas

class NovaRequisicao(BaseModel):
    direito_id: int
    titular_ref: str = Field(min_length=2, max_length=100)
    descricao: str | None = None
    prazo_dias: int = Field(default=15, ge=1, le=365)


class NovoStatus(BaseModel):
    status: Literal["aberta", "em_andamento", "concluida"]


@app.get("/direitos-titular")
def direitos_titular():
    return consultar("SELECT id, nome FROM direito_titular ORDER BY id")


@app.get("/empresas/{empresa_id}/requisicoes")
def listar_requisicoes(empresa_id: int):
    return consultar(
        """
        SELECT r.id,
               d.nome AS direito,
               r.titular_ref,
               r.descricao,
               to_char(r.data_requisicao, 'DD/MM/YYYY') AS data_requisicao,
               r.prazo_dias,
               to_char(r.data_requisicao + r.prazo_dias, 'DD/MM/YYYY') AS data_limite,
               r.status,
               (r.status <> 'concluida'
                AND CURRENT_DATE > r.data_requisicao + r.prazo_dias) AS atrasada,
               (r.data_requisicao + r.prazo_dias - CURRENT_DATE) AS dias_restantes
        FROM requisicao_titular r
        JOIN direito_titular d ON d.id = r.direito_id
        WHERE r.empresa_id = %s
        ORDER BY r.id DESC
        """,
        (empresa_id,),
    )


@app.post("/empresas/{empresa_id}/requisicoes", status_code=201)
def criar_requisicao(empresa_id: int, requisicao: NovaRequisicao):
    exigir_escrita()
    if not consultar("SELECT 1 FROM empresa WHERE id = %s", (empresa_id,)):
        raise HTTPException(status_code=404, detail="Empresa não encontrada")
    if not consultar(
        "SELECT 1 FROM direito_titular WHERE id = %s", (requisicao.direito_id,)
    ):
        raise HTTPException(status_code=422, detail="Direito inválido")
    return consultar(
        """
        INSERT INTO requisicao_titular
            (empresa_id, direito_id, titular_ref, descricao, prazo_dias)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            empresa_id,
            requisicao.direito_id,
            requisicao.titular_ref,
            requisicao.descricao,
            requisicao.prazo_dias,
        ),
    )[0]


@app.patch("/requisicoes/{requisicao_id}")
def atualizar_requisicao(requisicao_id: int, dados: NovoStatus):
    exigir_escrita()
    linhas = consultar(
        """
        UPDATE requisicao_titular
        SET status = %s,
            concluida_em = CASE WHEN %s = 'concluida' THEN CURRENT_DATE ELSE NULL END
        WHERE id = %s
        RETURNING id, status
        """,
        (dados.status, dados.status, requisicao_id),
    )
    if not linhas:
        raise HTTPException(status_code=404, detail="Requisição não encontrada")
    return linhas[0]