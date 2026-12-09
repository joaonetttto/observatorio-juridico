import glob
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash




PADRAO_LEI = re.compile(r"(?<!\d)0?13\.?709(?!\d)")
NOMES_FORTES = ["lgpd", "lei geral de proteção de dados"]
CAMPOS = [
    "ementa",
    "referenciasLegislativas",
    "termosAuxiliares",
    "informacoesComplementares",
    "notas",
]


def texto_do_acordao(acordao):
    partes = []
    for campo in CAMPOS:
        valor = acordao.get(campo)
        if not valor:
            continue
        if isinstance(valor, str):
            partes.append(valor)
        else:
            partes.append(json.dumps(valor, ensure_ascii=False))
    texto = " ".join(partes).lower()
    return re.sub(r"(\\n|\s)+", " ", texto)


def posicao_forte(texto):
    posicoes = []
    achou = PADRAO_LEI.search(texto)
    if achou:
        posicoes.append(achou.start())
    for nome in NOMES_FORTES:
        posicao = texto.find(nome)
        if posicao >= 0:
            posicoes.append(posicao)
    return min(posicoes) if posicoes else None


def trecho(texto, posicao, tamanho=120):
    inicio = max(0, posicao - tamanho)
    fim = min(len(texto), posicao + tamanho)
    return texto[inicio:fim].replace("\n", " ")


todos = {}
for caminho in sorted(glob.glob(os.path.join("dados", "*.json"))):
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            for acordao in json.load(arquivo):
                todos[acordao["id"]] = acordao
    except (json.JSONDecodeError, UnicodeDecodeError):
        print("Ignorado (erro no arquivo):", os.path.basename(caminho))

fortes = []
fracos = []
for acordao in todos.values():
    texto = texto_do_acordao(acordao)
    posicao = posicao_forte(texto)
    if posicao is not None:
        fortes.append((acordao, texto, posicao))
    elif "dados pessoais" in texto:
        fracos.append((acordao, texto, texto.find("dados pessoais")))

print("Acórdãos únicos:", len(todos))
print("Fortes (citam a LGPD / Lei 13.709):", len(fortes))
print("Fracos (só falam 'dados pessoais'):", len(fracos))

print()
print("FORTES por órgão julgador:")
for orgao, qtd in Counter(a.get("nomeOrgaoJulgador") for a, _, _ in fortes).most_common():
    print(f"  {orgao}: {qtd}")

print("FORTES por ano da decisão:")
por_ano = Counter((a.get("dataDecisao") or "")[:4] for a, _, _ in fortes)
for ano, qtd in sorted(por_ano.items()):
    print(f"  {ano}: {qtd}")


def mostrar(titulo, lista):
    print()
    print("=" * 60)
    print(titulo)
    for acordao, texto, posicao in lista[:5]:
        print("-" * 60)
        print("ID:", acordao.get("id"), "|", acordao.get("nomeOrgaoJulgador"))
        print("Classe:", acordao.get("descricaoClasse"))
        print("Trecho:", "..." + trecho(texto, posicao) + "...")


mostrar("EXEMPLOS FORTES", fortes)
mostrar("EXEMPLOS FRACOS", fracos)
senhas = PasswordHash.recommended()
HASH_FALSO = senhas.hash("senha-falsa-para-igualar-o-tempo")
esquema_bearer = HTTPBearer(auto_error=False)
ALGORITMO_JWT = "HS256"
DURACAO_TOKEN_HORAS = 8


class Cadastro(BaseModel):
    empresa_nome: str = Field(min_length=2, max_length=200)
    setor: str | None = Field(default=None, max_length=100)
    email: str = Field(min_length=5, max_length=200)
    senha: str = Field(min_length=8, max_length=200)


class Login(BaseModel):
    email: str = Field(max_length=200)
    senha: str = Field(max_length=200)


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