import os
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.rows import dict_row
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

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


# ---------------------------------------------------------------------------
# Rotas públicas (dados abertos do observatório)
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Autenticação
# ---------------------------------------------------------------------------

senhas = PasswordHash.recommended()
HASH_FALSO = senhas.hash("senha-falsa-para-igualar-o-tempo")
esquema_bearer = HTTPBearer(auto_error=False)
ALGORITMO_JWT = "HS256"
DURACAO_TOKEN_HORAS = 8


def exigir_escrita():
    if os.getenv("PERMITIR_ESCRITA") != "1":
        raise HTTPException(status_code=403, detail="Escrita desativada neste ambiente")


def segredo_jwt():
    segredo = os.getenv("JWT_SECRET")
    if not segredo or len(segredo) < 32:
        raise HTTPException(status_code=500, detail="Autenticação não configurada")
    return segredo


def criar_token(usuario_id, empresa_id):
    validade = datetime.now(timezone.utc) + timedelta(hours=DURACAO_TOKEN_HORAS)
    corpo = {"sub": str(usuario_id), "empresa_id": empresa_id, "exp": validade}
    return jwt.encode(corpo, segredo_jwt(), algorithm=ALGORITMO_JWT)


def usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
):
    if credenciais is None:
        raise HTTPException(status_code=401, detail="Não autenticado")
    try:
        dados = jwt.decode(
            credenciais.credentials, segredo_jwt(), algorithms=[ALGORITMO_JWT]
        )
        return {"id": int(dados["sub"]), "empresa_id": dados["empresa_id"]}
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Não autenticado") from None


def empresa_do_usuario(empresa_id: int, usuario=Depends(usuario_atual)):
    if usuario["empresa_id"] != empresa_id:
        raise HTTPException(status_code=403, detail="Sem acesso a esta empresa")
    return empresa_id


class Cadastro(BaseModel):
    empresa_nome: str = Field(min_length=2, max_length=200)
    setor: str | None = Field(default=None, max_length=100)
    email: str = Field(min_length=5, max_length=200)
    senha: str = Field(min_length=8, max_length=200)


class Login(BaseModel):
    email: str = Field(max_length=200)
    senha: str = Field(max_length=200)


@app.post("/auth/cadastro", status_code=201)
def cadastrar(dados: Cadastro):
    if os.getenv("PERMITIR_CADASTRO") != "1":
        raise HTTPException(status_code=403, detail="Cadastro desativado neste ambiente")
    segredo_jwt()
    email = dados.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=422, detail="E-mail inválido")
    with conectar() as conexao:
        with conexao.cursor() as cursor:
            cursor.execute("SELECT 1 FROM usuario WHERE email = %s", (email,))
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="E-mail já cadastrado")
            cursor.execute(
                "INSERT INTO empresa (nome, setor) VALUES (%s, %s) RETURNING id",
                (dados.empresa_nome, dados.setor),
            )
            empresa_id = cursor.fetchone()["id"]
            cursor.execute(
                "INSERT INTO usuario (empresa_id, email, senha_hash) "
                "VALUES (%s, %s, %s) RETURNING id",
                (empresa_id, email, senhas.hash(dados.senha)),
            )
            usuario_id = cursor.fetchone()["id"]
    return {"access_token": criar_token(usuario_id, empresa_id), "token_type": "bearer"}


@app.post("/auth/login")
def entrar(dados: Login):
    email = dados.email.strip().lower()
    linhas = consultar(
        "SELECT id, empresa_id, senha_hash FROM usuario WHERE email = %s", (email,)
    )
    usuario = linhas[0] if linhas else None
    hash_conferido = usuario["senha_hash"] if usuario else HASH_FALSO
    senha_ok = senhas.verify(dados.senha, hash_conferido)
    if usuario is None or not senha_ok:
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos")
    return {
        "access_token": criar_token(usuario["id"], usuario["empresa_id"]),
        "token_type": "bearer",
    }


@app.get("/eu")
def eu(usuario=Depends(usuario_atual)):
    linhas = consultar(
        """
        SELECT u.email, e.id AS empresa_id, e.nome AS empresa_nome
        FROM usuario u JOIN empresa e ON e.id = u.empresa_id
        WHERE u.id = %s
        """,
        (usuario["id"],),
    )
    if not linhas:
        raise HTTPException(status_code=401, detail="Não autenticado")
    return linhas[0]


# ---------------------------------------------------------------------------
# Plataforma de conformidade (exige login e só enxerga a própria empresa)
# ---------------------------------------------------------------------------


class NovoTratamento(BaseModel):
    nome: str = Field(min_length=2, max_length=200)
    finalidade: str = Field(min_length=3)
    base_legal_id: int
    categorias_dados: str | None = None
    dados_sensiveis: bool = False
    compartilha_com_terceiros: bool = False
    prazo_retencao: str | None = Field(default=None, max_length=100)
    tema_juridico: str | None = Field(default=None, max_length=60)


class NovaRequisicao(BaseModel):
    direito_id: int
    titular_ref: str = Field(min_length=2, max_length=100)
    descricao: str | None = None
    prazo_dias: int = Field(default=15, ge=1, le=365)


class NovoStatus(BaseModel):
    status: Literal["aberta", "em_andamento", "concluida"]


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


@app.get("/direitos-titular")
def direitos_titular():
    return consultar("SELECT id, nome FROM direito_titular ORDER BY id")


@app.get("/empresas/{empresa_id}/tratamentos")
def listar_tratamentos(empresa_id: int = Depends(empresa_do_usuario)):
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


@app.post("/empresas/{empresa_id}/tratamentos", status_code=201)
def criar_tratamento(
    tratamento: NovoTratamento, empresa_id: int = Depends(empresa_do_usuario)
):
    exigir_escrita()
    if not consultar(
        "SELECT 1 FROM base_legal WHERE id = %s", (tratamento.base_legal_id,)
    ):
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


@app.get("/empresas/{empresa_id}/requisicoes")
def listar_requisicoes(empresa_id: int = Depends(empresa_do_usuario)):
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
def criar_requisicao(
    requisicao: NovaRequisicao, empresa_id: int = Depends(empresa_do_usuario)
):
    exigir_escrita()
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
def atualizar_requisicao(
    requisicao_id: int, dados: NovoStatus, usuario=Depends(usuario_atual)
):
    exigir_escrita()
    linhas = consultar(
        """
        UPDATE requisicao_titular
        SET status = %s,
            concluida_em = CASE WHEN %s = 'concluida' THEN CURRENT_DATE ELSE NULL END
        WHERE id = %s AND empresa_id = %s
        RETURNING id, status
        """,
        (dados.status, dados.status, requisicao_id, usuario["empresa_id"]),
    )
    if not linhas:
        raise HTTPException(status_code=404, detail="Requisição não encontrada")
    return linhas[0]