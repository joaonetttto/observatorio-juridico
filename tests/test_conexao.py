import conexao


def test_usa_a_url_de_coleta_quando_definida(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        conexao.psycopg, "connect", lambda *a, **k: chamadas.append((a, k))
    )
    monkeypatch.setenv("COLETA_DATABASE_URL", "postgresql://exemplo")
    conexao.conectar()
    assert chamadas[0][0][0] == "postgresql://exemplo"


def test_usa_as_variaveis_locais_sem_url(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        conexao.psycopg, "connect", lambda *a, **k: chamadas.append((a, k))
    )
    monkeypatch.delenv("COLETA_DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "localhost")
    conexao.conectar()
    assert chamadas[0][1]["host"] == "localhost"