import sys
from pathlib import Path

from conexao import conectar

caminho = Path(sys.argv[1])
with conectar() as conexao:
    conexao.execute(caminho.read_text(encoding="utf-8"))
print("Aplicado:", caminho.name)