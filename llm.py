"""Chat com o modelo via OpenRouter: ele escolhe a função, o Python calcula."""

import json
import os
import unicodedata

from dotenv import load_dotenv
from openai import OpenAI

import metrics
from preprocess import BASE

load_dotenv(BASE / ".env")

INSTRUCOES = (
    "Você é o assistente de vendas Data Pilot. Responda em português. "
    "Todo número deve vir das ferramentas: nunca calcule nem invente valores. "
    "Todos os filtros são opcionais: sem período na pergunta, considere a base inteira "
    "e não peça datas. "
    "Se nenhuma ferramenta responder à pergunta, diga isso. "
    "Se o resultado for sem_dados, diga que não houve pedidos com esses filtros; "
    "não responda zero. "
    "Se o resultado trouxer uma frase, responda com ela (traduzida para o idioma da "
    "resposta) e nunca diga que não houve vendas."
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
    "total_pedidos": (metrics.total_pedidos, "Quantidade de vendas. Use sempre que perguntarem quantas vendas ou pedidos houve."),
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


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto.strip().lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


# Outros jeitos de pedir a mesma categoria
APELIDOS = {"moveis": "Imobiliário", "imoveis": "Imobiliário", "mobiliario": "Imobiliário"}


def frase_vendas(total: int, canceladas: int) -> str:
    """Frase pronta, para o modelo não dizer "não houve venda" quando houve cancelamento."""
    inicio = "Houve 1 venda" if total == 1 else f"Houve {total} vendas"
    if canceladas == total:
        return inicio + (", porém foi cancelada." if total == 1 else ", porém foram canceladas.")
    fim = "1 foi cancelada" if canceladas == 1 else f"{canceladas} foram canceladas"
    return f"{inicio}, porém {fim}."


def nome_oficial(df, coluna: str, valor: str) -> str:
    """Acha o nome como está na base, sem ligar para acento ou maiúscula."""
    opcoes = sorted(df[coluna].dropna().unique())
    procurado = APELIDOS.get(sem_acento(valor), valor)
    for opcao in opcoes:
        if sem_acento(opcao) == sem_acento(procurado):
            return opcao
    # Erro diferente de "sem vendas": o nome é que não existe
    raise ValueError(f"{coluna} '{valor}' não existe. Opções: {', '.join(opcoes)}")


def executar(df, nome: str, argumentos: str) -> str:
    """Executa a função pedida pelo modelo e devolve o resultado em JSON."""
    try:
        funcao, _ = FUNCOES[nome]
        filtros = json.loads(argumentos or "{}")
        for coluna in ("categoria", "cidade"):
            if filtros.get(coluna):
                filtros[coluna] = nome_oficial(df, coluna, filtros[coluna])
        dados = metrics.filtrar(df, **filtros)
        if dados.empty:
            # Sem isto, "nenhum pedido" viraria 0% ou R$ 0 e pareceria um resultado real
            return json.dumps({"sem_dados": "Nenhum pedido encontrado com esses filtros."},
                              ensure_ascii=False)
        conta_vendas = nome not in ("taxa_cancelamento", "cancelamento_por_mes")
        pedidos = dados.drop_duplicates("pedido_id")
        canceladas = int((pedidos["status"] == "cancelado").sum())
        if conta_vendas and canceladas and (nome == "total_pedidos" or canceladas == len(pedidos)):
            # Só a frase: com números soltos, o modelo omitia as canceladas
            return json.dumps({"frase": frase_vendas(len(pedidos), canceladas)}, ensure_ascii=False)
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
    nomes = (
        f"Categorias da base: {', '.join(sorted(df['categoria'].dropna().unique()))}. "
        f"Cidades da base: {', '.join(sorted(df['cidade'].dropna().unique()))}. "
        "Se o usuário escrever um nome parecido (ex.: móveis ou imóveis para Imobiliário), use o da base "
        "e diga qual usou."
    )
    mensagens = [{"role": "system", "content": f"{INSTRUCOES} {nomes} Idioma da resposta: {idioma}."}, *historico]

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
