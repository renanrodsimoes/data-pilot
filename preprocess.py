"""ETL: lê data/sales.csv, limpa e salva data_processed/sales_clean.csv."""

from pathlib import Path

import pandas as pd

BASE = Path(__file__).parent
ENTRADA = BASE / "data" / "sales.csv"
SAIDA = BASE / "data_processed" / "sales_clean.csv"


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # errors="coerce": uma data inválida vira vazio (NaT) em vez de quebrar o script
    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    df["mes"] = df["data"].dt.strftime("%Y-%m")
    # " Concluido" e "CONCLUIDO" passam a ser "concluido"
    df["status"] = df["status"].str.strip().str.lower()
    # Remove as duplicadas depois de padronizar, para pegar também as quase iguais
    df = df.drop_duplicates()
    df["receita"] = (df["quantidade"] * df["preco_unitario"]).round(2)
    return df


def main() -> None:
    bruto = pd.read_csv(ENTRADA)
    limpo = limpar(bruto)

    SAIDA.parent.mkdir(exist_ok=True)
    limpo.to_csv(SAIDA, index=False, sep=";", decimal=",")

    print(f"Linhas originais: {len(bruto)}")
    print(f"Linhas após a limpeza: {len(limpo)}")
    print(f"Datas inválidas: {limpo['data'].isna().sum()}")
    print(f"Arquivo salvo em: {SAIDA}")


if __name__ == "__main__":
    main()
