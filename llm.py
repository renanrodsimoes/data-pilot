"""Chat com o modelo via OpenRouter: ele escolhe a função, o Python calcula."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

import metrics
from preprocess import BASE

load_dotenv(BASE / ".env")

INSTRUCOES = (
    "Você é o assistente de vendas Data Pilot. Responda em português. "
    "Todo número deve vir das ferramentas: nunca calcule nem invente valores. "
    "Se nenhuma ferramenta responder à pergunta, diga isso. "
    "Se o resultado for sem_dados, diga que não houve pedidos com esses filtros; "
    "não responda zero."
)

FILTROS = {
    "categoria": {"type": "string", "description": "Categoria do produto, ex.: Acessórios"},
    "cidade": {"type": "string", "description": "Cidade da venda, ex.: Recife"},
    "data_inicio": {"type": "string", "description": "Data inicial AAAA-MM-DD"},
    "data_fim": {"type": "string", "description": "Data final AAAA-MM-DD"},
}

# nome -> (função, descrição que o modelo lê para escolher)
FUNCOES = {
    "receita_total": (metrics.receita_total, "Faturamento total em reais dos pedidos concluídos."),
    "total_pedidos": (metrics.total_pedidos, "Quantidade de pedidos concluídos."),
    "ticket_medio": (metrics.ticket_medio, "Valor médio por pedido concluído."),
    "clientes_unicos": (metrics.clientes_unicos, "Número de clientes diferentes que compraram."),
    "taxa_cancelamento": (metrics.taxa_cancelamento, "Percentual de pedidos cancelados."),
    "cancelamento_por_mes": (metrics.cancelamento_por_mes, "Taxa de cancelamento de cada mês, com total de pedidos e cancelados."),
    "receita_por_mes": (metrics.receita_por_mes, "Receita de cada mês."),
    "receita_por_cidade": (metrics.receita_por_cidade, "Valor vendido em cada cidade. Use para separar ou comparar vendas por cidade."),
    "top_cidades": (metrics.top_cidades, "Ranking das 5 cidades que mais vendem."),
}

FERRAMENTAS = [
    {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {"type": "object", "properties": FILTROS},
        },
    }
    for nome, (_, descricao) in FUNCOES.items()
]


def executar(df, nome: str, argumentos: str) -> str:
    """Executa a função pedida pelo modelo e devolve o resultado em JSON."""
    try:
        funcao, _ = FUNCOES[nome]
        filtros = json.loads(argumentos or "{}")
        dados = metrics.filtrar(df, **filtros)
        if dados.empty:
            # Sem isto, "nenhum pedido" viraria 0% ou R$ 0 e pareceria um resultado real
            return json.dumps({"sem_dados": "Nenhum pedido encontrado com esses filtros."},
                              ensure_ascii=False)
        resultado = funcao(dados)
        if hasattr(resultado, "to_dict"):
            resultado = resultado.to_dict(orient="records")
        return json.dumps(resultado, ensure_ascii=False)
    except (KeyError, TypeError, ValueError) as erro:
        # O modelo recebe o erro e pode tentar de novo
        return json.dumps({"erro": str(erro)}, ensure_ascii=False)


def criar_cliente() -> OpenAI:
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    )


def perguntar(df, historico: list, cliente=None, idioma="Português") -> str:
    cliente = cliente or criar_cliente()
    modelo = os.getenv("OPENROUTER_MODEL", "openrouter/free")
    mensagens = [{"role": "system", "content": f"{INSTRUCOES} Idioma da resposta: {idioma}."}, *historico]

    for _ in range(5):  # limite para o modelo não ficar em loop
        resposta = cliente.chat.completions.create(
            model=modelo, messages=mensagens, tools=FERRAMENTAS
        )
        mensagem = resposta.choices[0].message
        if not mensagem.tool_calls:
            return mensagem.content or "O modelo não respondeu. Tente de novo."

        mensagens.append(mensagem.model_dump(exclude_none=True))
        for chamada in mensagem.tool_calls:
            mensagens.append({
                "role": "tool",
                "tool_call_id": chamada.id,
                "content": executar(df, chamada.function.name, chamada.function.arguments),
            })

    return "Não consegui concluir a resposta. Reformule a pergunta."
