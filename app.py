"""Interface: rode com `streamlit run app.py`."""

import os

import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

import llm
import metrics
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


def grafico_cidades(dados) -> None:
    # A seleção do clique anterior fica guardada na chave do gráfico
    estado = st.session_state.get("cidades")
    pontos = estado["selection"]["points"] if estado else []
    escolhida = pontos[0]["y"] if pontos else None

    ranking = metrics.top_cidades(dados)
    cores = [CORES_CIDADES.get(c, ("#DDD6FE", "#6D28D9"))[c == escolhida]
             for c in ranking["cidade"]]
    figura = px.bar(ranking, x="receita", y="cidade", orientation="h",
                    title="5 cidades que mais vendem (clique em uma barra)",
                    labels={"cidade": "", "receita": "Receita (R$)"})
    figura.update_traces(marker_color=cores, selected_marker_opacity=1,
                         unselected_marker_opacity=1)
    figura.update_yaxes(autorange="reversed")
    st.plotly_chart(figura, key="cidades", on_select="rerun", selection_mode="points")

    if escolhida in set(ranking["cidade"]):
        cidade = metrics.filtrar(dados, cidade=escolhida)
        st.subheader(escolhida)
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Receita", moeda(metrics.receita_total(cidade)), border=True)
        c2.metric("Pedidos", metrics.total_pedidos(cidade), border=True)
        c3.metric("Ticket médio", moeda(metrics.ticket_medio(cidade)), border=True)
        c4.metric("Clientes únicos", metrics.clientes_unicos(cidade), border=True)
        c5.metric("Cancelamento", f"{metrics.taxa_cancelamento(cidade):.2f}%".replace(".", ","), border=True)


def painel() -> None:
    st.title("📊 Painel de vendas")
    opcoes = ["Todas", *sorted(df["categoria"].unique())]
    categoria = st.sidebar.selectbox("Categoria", opcoes)
    dados = metrics.filtrar(df, categoria=None if categoria == "Todas" else categoria)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Receita total", moeda(metrics.receita_total(dados)), border=True)
    c2.metric("Pedidos", metrics.total_pedidos(dados), border=True)
    c3.metric("Ticket médio", moeda(metrics.ticket_medio(dados)), border=True)
    c4.metric("Clientes únicos", metrics.clientes_unicos(dados), border=True)
    c5.metric("Cancelamento", f"{metrics.taxa_cancelamento(dados):.2f}%".replace(".", ","), border=True)

    mensal = px.bar(metrics.receita_por_mes(dados), x="mes", y="receita",
                    title="Receita por mês", labels={"mes": "Mês", "receita": "Receita (R$)"})
    mensal.update_xaxes(type="category")
    st.plotly_chart(mensal)

    grafico_cidades(dados)


def conversa() -> None:
    st.title("💬 Converse com os dados")
    # Relê o .env a cada atualização: não precisa reiniciar após salvar a chave
    load_dotenv(BASE / ".env", override=True)
    if not os.getenv("OPENROUTER_API_KEY"):
        st.warning("Configure OPENROUTER_API_KEY no arquivo .env para usar o chat.")
        return

    historico = st.session_state.setdefault("historico", [])
    for item in historico:
        st.chat_message(item["role"]).write(item["content"])

    pergunta = st.chat_input("Ex.: qual foi a receita de Acessórios?")
    if not pergunta:
        return

    st.chat_message("user").write(pergunta)
    novo = [*historico, {"role": "user", "content": pergunta}]
    try:
        with st.spinner("Consultando..."):
            resposta = llm.perguntar(df, novo)
    except Exception as erro:  # modelo gratuito falha às vezes
        st.error(f"Falha ao consultar o modelo: {erro}")
        return

    st.chat_message("assistant").write(resposta)
    st.session_state["historico"] = [*novo, {"role": "assistant", "content": resposta}]


st.sidebar.title("📊 Análise de dados")
menu = st.sidebar.radio("Filtros", ["Painel", "Conversa"])
st.sidebar.caption("Este app roda em http://localhost:8502")
if menu == "Painel":
    painel()
else:
    conversa()
