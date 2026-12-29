"""Uma função por pergunta de negócio. O painel e o chat usam as mesmas."""

import pandas as pd

from preprocess import SAIDA


def carregar_dados() -> pd.DataFrame:
    return pd.read_csv(SAIDA, sep=";", decimal=",", parse_dates=["data"])


def filtrar(df, categoria=None, cidade=None, data_inicio=None, data_fim=None):
    """Filtros opcionais. Datas no formato AAAA-MM-DD."""
    if categoria:
        df = df[df["categoria"].str.lower() == categoria.strip().lower()]
    if cidade:
        df = df[df["cidade"].str.lower() == cidade.strip().lower()]
    if data_inicio:
        df = df[df["data"] >= pd.to_datetime(data_inicio)]
    if data_fim:
        df = df[df["data"] <= pd.to_datetime(data_fim)]
    return df


def concluidos(df):
    return df[df["status"] == "concluido"]


def receita_total(df) -> float:
    return round(float(concluidos(df)["receita"].sum()), 2)


def total_pedidos(df) -> int:
    return int(concluidos(df)["pedido_id"].nunique())


def ticket_medio(df) -> float:
    pedidos = total_pedidos(df)
    return round(receita_total(df) / pedidos, 2) if pedidos else 0.0


def clientes_unicos(df) -> int:
    return int(concluidos(df)["cliente_id"].nunique())


def taxa_cancelamento(df) -> float:
    """Percentual sobre todos os pedidos, não só os concluídos."""
    todos = df["pedido_id"].nunique()
    cancelados = df[df["status"] == "cancelado"]["pedido_id"].nunique()
    return round(cancelados / todos * 100, 2) if todos else 0.0


def cancelamento_por_mes(df) -> pd.DataFrame:
    """Percentual de cancelados em cada mês, com as quantidades que o geraram."""
    pedidos = df.dropna(subset=["mes"]).drop_duplicates("pedido_id")
    mensal = (
        pedidos.assign(cancelado=pedidos["status"] == "cancelado")
        .groupby("mes", as_index=False)
        .agg(pedidos=("pedido_id", "count"), cancelados=("cancelado", "sum"))
    )
    mensal["taxa"] = (mensal["cancelados"] / mensal["pedidos"] * 100).round(2)
    return mensal


def receita_por_mes(df) -> pd.DataFrame:
    # O groupby ignora linhas sem mês (datas inválidas)
    return concluidos(df).groupby("mes", as_index=False)["receita"].sum().round(2)


def receita_por_cidade(df) -> pd.DataFrame:
    """Todas as cidades, da que mais vende para a que menos vende."""
    return (
        concluidos(df)
        .groupby("cidade", as_index=False)["receita"]
        .sum()
        .round(2)
        .sort_values("receita", ascending=False)
    )


def top_cidades(df, quantidade=5) -> pd.DataFrame:
    """Melhoria: as cidades que mais vendem."""
    return (
        concluidos(df)
        .groupby("cidade", as_index=False)["receita"]
        .sum()
        .round(2)
        .nlargest(quantidade, "receita")
    )
