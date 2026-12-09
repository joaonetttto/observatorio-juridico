from fastapi.testclient import TestClient

from api import app, pontuar_risco, senhas

client = TestClient(app)


def test_saude_responde_ok():
    resposta = client.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_busca_exige_um_termo():
    assert client.get("/acordaos-busca").status_code == 422


def test_busca_recusa_termo_muito_curto():
    assert client.get("/acordaos-busca?q=a").status_code == 422


def test_endpoint_devolve_o_que_vem_do_banco(monkeypatch):
    dados_falsos = [{"ano": 2025, "quantidade": 3}]
    monkeypatch.setattr("api.consultar", lambda sql, parametros=None: dados_falsos)

    resposta = client.get("/processos-por-ano")

    assert resposta.status_code == 200
    assert resposta.json() == dados_falsos
    
def test_resumo_devolve_um_objeto(monkeypatch):
    monkeypatch.setattr("api.consultar", lambda sql, parametros=None: [{"processos": 1}])
    assert client.get("/resumo").json() == {"processos": 1}
    
def test_escrita_desativada_por_padrao(monkeypatch):
    monkeypatch.delenv("PERMITIR_ESCRITA", raising=False)
    resposta = client.post("/empresas", json={"nome": "Empresa Teste"})
    assert resposta.status_code == 403


def test_risco_alto_com_dados_sensiveis_e_compartilhamento():
    tratamento = {
        "dados_sensiveis": True,
        "compartilha_com_terceiros": True,
        "prazo_retencao": None,
    }
    assert pontuar_risco(tratamento) == (6, "alto")


def test_risco_baixo_sem_fatores():
    tratamento = {
        "dados_sensiveis": False,
        "compartilha_com_terceiros": False,
        "prazo_retencao": "5 anos",
    }
    assert pontuar_risco(tratamento) == (0, "baixo")
    
def test_criar_requisicao_com_escrita_desativada(monkeypatch):
    monkeypatch.delenv("PERMITIR_ESCRITA", raising=False)
    corpo = {"direito_id": 1, "titular_ref": "Titular 001"}
    assert client.post("/empresas/1/requisicoes", json=corpo).status_code == 403


def test_atualizar_requisicao_com_escrita_desativada(monkeypatch):
    monkeypatch.delenv("PERMITIR_ESCRITA", raising=False)
    resposta = client.patch("/requisicoes/1", json={"status": "concluida"})
    assert resposta.status_code == 403


def test_status_invalido_e_recusado(monkeypatch):
    monkeypatch.setenv("PERMITIR_ESCRITA", "1")
    resposta = client.patch("/requisicoes/1", json={"status": "inventado"})
    assert resposta.status_code == 422


def test_listar_requisicoes_devolve_o_que_vem_do_banco(monkeypatch):
    dados = [{"id": 1, "direito": "Acesso aos dados", "atrasada": False}]
    monkeypatch.setattr("api.consultar", lambda sql, parametros=None: dados)
    assert client.get("/empresas/1/requisicoes").json() == dados
    
def test_eu_sem_token_devolve_401():
    assert client.get("/eu").status_code == 401


def test_eu_com_token_invalido_devolve_401(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    resposta = client.get("/eu", headers={"Authorization": "Bearer lixo"})
    assert resposta.status_code == 401


def test_login_com_email_inexistente_devolve_401(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    monkeypatch.setattr("api.consultar", lambda sql, parametros=None: [])
    corpo = {"email": "a@b.com", "senha": "qualquer-senha"}
    assert client.post("/auth/login", json=corpo).status_code == 401


def test_login_correto_devolve_token_que_abre_o_eu(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    hash_certo = senhas.hash("senha-segura-123")

    def banco_falso(sql, parametros=None):
        if "JOIN empresa" in sql:
            return [{"email": "a@b.com", "empresa_id": 7, "empresa_nome": "Empresa X"}]
        return [{"id": 1, "empresa_id": 7, "senha_hash": hash_certo}]

    monkeypatch.setattr("api.consultar", banco_falso)
    corpo = {"email": "a@b.com", "senha": "senha-segura-123"}
    resposta = client.post("/auth/login", json=corpo)
    assert resposta.status_code == 200

    token = resposta.json()["access_token"]
    dados = client.get("/eu", headers={"Authorization": f"Bearer {token}"}).json()
    assert dados["empresa_id"] == 7


def test_login_com_senha_errada_devolve_401(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    hash_certo = senhas.hash("senha-segura-123")
    monkeypatch.setattr(
        "api.consultar",
        lambda sql, parametros=None: [
            {"id": 1, "empresa_id": 7, "senha_hash": hash_certo}
        ],
    )
    corpo = {"email": "a@b.com", "senha": "senha-errada-999"}
    assert client.post("/auth/login", json=corpo).status_code == 401


def test_cadastro_desativado_por_padrao(monkeypatch):
    monkeypatch.delenv("PERMITIR_CADASTRO", raising=False)
    corpo = {"empresa_nome": "Empresa X", "email": "a@b.com", "senha": "senha-segura-123"}
    assert client.post("/auth/cadastro", json=corpo).status_code == 403


def test_cadastro_recusa_senha_curta(monkeypatch):
    monkeypatch.setenv("PERMITIR_CADASTRO", "1")
    corpo = {"empresa_nome": "Empresa X", "email": "a@b.com", "senha": "curta"}
    assert client.post("/auth/cadastro", json=corpo).status_code == 422