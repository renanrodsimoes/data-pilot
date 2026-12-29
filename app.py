"""Interface: rode com `streamlit run app.py`."""

import os

import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

import llm
import metrics
from preprocess import BASE, SAIDA

st.set_page_config(page_title="Data Pilot", page_icon="📊", layout="wide")

if not SAIDA.exists():
    st.error("Dados limpos não encontrados. Rode antes: python preprocess.py")
    st.stop()

df = metrics.carregar_dados()


def moeda(valor: float) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def painel() -> None:
    st.title("📊 Painel de vendas")
    opcoes = ["Todas", *sorted(df["categoria"].unique())]
    categoria = st.sidebar.selectbox("Categoria", opcoes)
    dados = metrics.filtrar(df, categoria=None if categoria == "Todas" else categoria)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Receita total", moeda(metrics.receita_total(dados)))
    c2.metric("Pedidos", metrics.total_pedidos(dados))
    c3.metric("Ticket médio", moeda(metrics.ticket_medio(dados)))
    c4.metric("Clientes únicos", metrics.clientes_unicos(dados))
    c5.metric("Cancelamento", f"{metrics.taxa_cancelamento(dados):.2f}%".replace(".", ","))

    mensal = px.bar(metrics.receita_por_mes(dados), x="mes", y="receita",
                    title="Receita por mês", labels={"mes": "Mês", "receita": "Receita (R$)"})
    mensal.update_xaxes(type="category")
    st.plotly_chart(mensal)

    cidades = px.bar(metrics.top_cidades(dados), x="receita", y="cidade", orientation="h",
                     title="5 cidades que mais vendem",
                     labels={"cidade": "", "receita": "Receita (R$)"})
    cidades.update_yaxes(autorange="reversed")
    st.plotly_chart(cidades)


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


menu = st.sidebar.radio("Menu", ["Painel", "Conversa"])
st.sidebar.caption("Este app roda em http://localhost:8502")
if menu == "Painel":
    painel()
else:
    conversa()
