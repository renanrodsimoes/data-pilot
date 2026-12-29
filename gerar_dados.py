"""Gera data/sales.csv com vendas fictícias, incluindo sujeiras para o ETL."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

PRODUTOS = [
    ("Notebook Pulse 14", "Eletrônicos", 3499.90),
    ("Luminária Smart", "Casa Inteligente", 189.90),
    ("Smart Speaker Mini", "Casa Inteligente", 399.90),
    ("Mouse Precision", "Acessórios", 159.90),
    ("Teclado Mecânico Pro", "Acessórios", 329.90),
    ("Webcam Full HD", "Acessórios", 219.90),
    ("Headset Cloud", "Acessórios", 279.90),
    ("Cadeira Ergo", "Imobiliário", 1259.90),
    ("Mesa Office", "Imobiliário", 899.90),
    ("Mochila Urban", "Utilidades", 249.90),
    ("Suporte para Notebook", "Utilidades", 139.90),
]
CIDADES = ["São Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba",
           "Recife", "Salvador", "Fortaleza", "Brasília"]
CANAIS = ["site", "aplicativo", "marketplace", "loja física"]
STATUS = ["concluido"] * 6 + ["Concluido", "CONCLUIDO", " concluido",
                              "cancelado", "Cancelado", " CANCELADO"]
COLUNAS = ["pedido_id", "data", "produto", "categoria", "cliente_id",
           "cidade", "canal", "quantidade", "preco_unitario", "status"]

linhas = []
for i in range(1, 221):
    produto, categoria, preco = random.choice(PRODUTOS)
    dia = date(2025, 1, 1) + timedelta(days=random.randrange(365))
    linhas.append([
        f"PED-{i:04d}",
        "data-invalida" if i % 70 == 0 else dia.isoformat(),
        produto,
        categoria,
        f"CLI-{random.randint(1, 80):03d}",
        random.choice(CIDADES),
        random.choice(CANAIS),
        random.randint(1, 5),
        preco,
        random.choice(STATUS),
    ])

# Linhas repetidas, para o drop_duplicates() ter o que remover
linhas += random.sample(linhas, 5)

destino = Path(__file__).parent / "data" / "sales.csv"
destino.parent.mkdir(exist_ok=True)
with destino.open("w", newline="", encoding="utf-8") as arquivo:
    escritor = csv.writer(arquivo)
    escritor.writerow(COLUNAS)
    escritor.writerows(linhas)

print(f"{len(linhas)} linhas salvas em {destino}")
