from fastapi.testclient import TestClient

from api import app, pontuar_risco, pontuar_risco, pontuar_risco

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