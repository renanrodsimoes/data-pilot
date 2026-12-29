"""Interface: rode com `streamlit run app.py`."""

import os
from base64 import b64encode
from functools import partial
from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

import llm
import metrics
from textos import TEXTOS
from preprocess import BASE, SAIDA

st.set_page_config(page_title="Análise de dados", page_icon="📊", layout="wide")

if not SAIDA.exists():
    st.error("Dados limpos não encontrados. Rode antes: python preprocess.py")
    st.stop()

df = metrics.carregar_dados()


def moeda(valor: float) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


# Para cada cidade: (cor suave, cor forte usada quando ela é clicada)
CORES_CIDADES = {
    "Belo Horizonte": ("#C4B5FD", "#6D28D9"),
    "Brasília": ("#BFDBFE", "#2563EB"),
    "Curitiba": ("#99F6E4", "#0D9488"),
    "Fortaleza": ("#FDE68A", "#D97706"),
    "Rio de Janeiro": ("#FBCFE8", "#DB2777"),
    "Salvador": ("#FECACA", "#DC2626"),
    "Recife": ("#D9F99D", "#65A30D"),
    "São Paulo": ("#CBD5E1", "#475569"),
}


def mostrar(figura, **opcoes) -> None:
    """Gráfico travado: não arrasta nem dá zoom sem querer."""
    figura.update_layout(dragmode=False)
    figura.update_xaxes(fixedrange=True)
    figura.update_yaxes(fixedrange=True)
    st.plotly_chart(figura, config={"displayModeBar": False, "scrollZoom": False,
                                    "doubleClick": False}, **opcoes)


def clicar_cidade(chave: str) -> None:
    """Clicar numa barra escolhe a cidade; clicar nela de novo desmarca."""
    pontos = st.session_state[chave]["selection"]["points"]
    if pontos:
        clicada = pontos[0]["y"]
        atual = st.session_state.get("cidade_escolhida")
        st.session_state.cidade_escolhida = None if clicada == atual else clicada
    # Gráfico com chave nova começa sem seleção, então o próximo clique sempre conta
    st.session_state.cliques = st.session_state.get("cliques", 0) + 1


def grafico_cidades(dados) -> str | None:
    """Desenha o ranking e devolve a cidade clicada, se houver."""
    escolhida = st.session_state.get("cidade_escolhida")

    ranking = metrics.top_cidades(dados)
    cores = [CORES_CIDADES.get(c, ("#DDD6FE", "#6D28D9"))[c == escolhida]
             for c in ranking["cidade"]]
    figura = px.bar(ranking, x="receita", y="cidade", orientation="h",
                    title=t["cidades"],
                    labels={"cidade": "", "receita": t["eixo_receita"]})
    figura.update_traces(marker_color=cores, selected_marker_opacity=1,
                         unselected_marker_opacity=1)
    figura.update_yaxes(autorange="reversed")
    chave = f"cidades_{st.session_state.get('cliques', 0)}"
    mostrar(figura, key=chave, on_select=partial(clicar_cidade, chave), selection_mode="points")

    if escolhida in set(ranking["cidade"]):
        cidade = metrics.filtrar(dados, cidade=escolhida)
        st.subheader(escolhida)
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric(t["receita"], moeda(metrics.receita_total(cidade)), border=True)
        c2.metric(t["pedidos"], metrics.total_pedidos(cidade), border=True)
        c3.metric(t["ticket"], moeda(metrics.ticket_medio(cidade)), border=True)
        c4.metric(t["clientes"], metrics.clientes_unicos(cidade), border=True)
        c5.metric(t["cancelamento"], f"{metrics.taxa_cancelamento(cidade):.2f}%".replace(".", ","), border=True)
        return escolhida
    return None


def grafico_cancelamento(dados, local: str) -> None:
    figura = px.bar(metrics.cancelamento_por_mes(dados), x="mes", y="taxa", text="taxa",
                    hover_data=["cancelados", "pedidos"],
                    title=f'{t["cancelamento_mensal"]}: {local}',
                    labels={"mes": t["mes"], "taxa": t["eixo_taxa"],
                            "cancelados": t["cancelados"], "pedidos": t["pedidos"]})
    figura.update_traces(marker_color="#DB2777", texttemplate="%{text:.0f}%")
    figura.update_xaxes(type="category")
    mostrar(figura)


def resumo(dados) -> pd.DataFrame:
    """Os indicadores da tela, em formato de tabela para exportar."""
    linhas = [
        (t["receita_total"], metrics.receita_total(dados)),
        (t["pedidos"], metrics.total_pedidos(dados)),
        (t["ticket"], metrics.ticket_medio(dados)),
        (t["clientes"], metrics.clientes_unicos(dados)),
        (t["cancelamento"], metrics.taxa_cancelamento(dados)),
    ]
    return pd.DataFrame(linhas, columns=[t["indicador"], t["valor"]], dtype=object)


def para_csv(tabela) -> bytes:
    # ";", vírgula decimal e utf-8-sig: abre certo no Excel em português
    return tabela.to_csv(index=False, sep=";", decimal=",", float_format="%.2f").encode("utf-8-sig")


# Ícone próprio no estilo de planilha: quadrado verde com um X branco
ICONE_EXCEL = "data:image/svg+xml;base64," + b64encode(
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    b'<rect width="24" height="24" rx="4" fill="#1D6F42"/>'
    b'<path d="M7 6l10 12M17 6L7 18" stroke="#fff" stroke-width="3"/></svg>'
).decode()


def para_excel(dados) -> bytes:
    arquivo = BytesIO()
    with pd.ExcelWriter(arquivo, engine="openpyxl", date_format="DD/MM/YYYY",
                        datetime_format="DD/MM/YYYY") as escritor:
        resumo(dados).to_excel(escritor, sheet_name=t["aba_resumo"], index=False)
        dados.to_excel(escritor, sheet_name=t["aba_vendas"], index=False)
        for aba in escritor.sheets.values():
            for coluna in aba.columns:
                aba.column_dimensions[coluna[0].column_letter].width = 20
    return arquivo.getvalue()


def exportar(dados) -> None:
    # O ícone vai por CSS: dentro do rótulo o Streamlit cortava o texto
    st.html(f'<style>.st-key-excel button p::before {{content: ""; display: inline-block; '
            f'width: 18px; height: 18px; margin-right: 8px; vertical-align: text-bottom; '
            f'background: url("{ICONE_EXCEL}") center / contain no-repeat;}}</style>')
    esquerda, direita = st.columns(2)
    esquerda.download_button(
        t["baixar_excel"], para_excel(dados), "analise_de_vendas.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch", key="excel")
    direita.download_button(t["baixar_csv"], para_csv(dados), "vendas.csv", "text/csv", width="stretch")


def painel() -> None:
    st.title(t["painel_titulo"])
    opcoes = ["Todas", *sorted(df["categoria"].unique())]
    categoria = st.sidebar.selectbox(t["categoria"], opcoes, key="categoria",
                                     format_func=lambda c: t["todas"] if c == "Todas" else c)
    dados = metrics.filtrar(df, categoria=None if categoria == "Todas" else categoria)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(t["receita_total"], moeda(metrics.receita_total(dados)), border=True)
    c2.metric(t["pedidos"], metrics.total_pedidos(dados), border=True)
    c3.metric(t["ticket"], moeda(metrics.ticket_medio(dados)), border=True)
    c4.metric(t["clientes"], metrics.clientes_unicos(dados), border=True)
    c5.metric(t["cancelamento"], f"{metrics.taxa_cancelamento(dados):.2f}%".replace(".", ","), border=True)

    # Cursor normal (seta) sobre os gráficos
    st.html("<style>.js-plotly-plot .draglayer * {cursor: default !important;}</style>")

    mensal = px.bar(metrics.receita_por_mes(dados), x="mes", y="receita",
                    title=t["por_mes"], labels={"mes": t["mes"], "receita": t["eixo_receita"]})
    mensal.update_xaxes(type="category")
    mostrar(mensal)

    cidade = grafico_cidades(dados)

    # Aparece ao escolher uma categoria ou ao clicar numa cidade
    if categoria != "Todas" or cidade:
        partes = [p for p in (categoria if categoria != "Todas" else None, cidade) if p]
        grafico_cancelamento(metrics.filtrar(dados, cidade=cidade), " · ".join(partes))

    exportar(dados)


def conversa() -> None:
    st.title(t["chat_titulo"])
    # Relê o .env a cada atualização: não precisa reiniciar após salvar a chave
    load_dotenv(BASE / ".env", override=True)
    if not os.getenv("OPENROUTER_API_KEY"):
        st.warning(t["sem_chave"])
        return

    historico = st.session_state.setdefault("historico", [])
    for item in historico:
        st.chat_message(item["role"]).write(item["content"])

    pergunta = st.chat_input(t["exemplo"])
    if not pergunta:
        return

    st.chat_message("user").write(pergunta)
    novo = [*historico, {"role": "user", "content": pergunta}]
    try:
        with st.spinner(t["consultando"]):
            resposta = llm.perguntar(df, novo, idioma=idioma)
    except Exception as erro:  # modelo gratuito falha às vezes
        st.error(f"{t['falha']}: {erro}")
        return

    st.chat_message("assistant").write(resposta)
    st.session_state["historico"] = [*novo, {"role": "assistant", "content": resposta}]


_, canto = st.columns([5, 1])
idioma = canto.selectbox("Idioma / Language", list(TEXTOS), key="idioma",
                         label_visibility="collapsed")
t = TEXTOS[idioma]

st.sidebar.title(t["titulo"])
menu = st.sidebar.radio(t["filtros"], ["Painel", "Conversa"], key="menu",
                        format_func=lambda m: t[m])
st.sidebar.caption(t["endereco"])
if menu == "Painel":
    painel()
else:
    conversa()
