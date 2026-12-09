import sys

from pwdlib import PasswordHash

from conexao import conectar

email = sys.argv[1].strip().lower()
senha = sys.argv[2]
nome_empresa = sys.argv[3]

hash_senha = PasswordHash.recommended().hash(senha)

with conectar() as conexao:
    with conexao.cursor() as cursor:
        cursor.execute("SELECT id FROM empresa WHERE nome = %s", (nome_empresa,))
        empresa = cursor.fetchone()
        if empresa is None:
            raise SystemExit("Empresa não encontrada")
        cursor.execute(
            """
            INSERT INTO usuario (empresa_id, email, senha_hash)
            VALUES (%s, %s, %s)
            ON CONFLICT (email) DO UPDATE
                SET senha_hash = EXCLUDED.senha_hash, empresa_id = EXCLUDED.empresa_id
            """,
            (empresa[0], email, hash_senha),
        )
print("Usuário pronto:", email)