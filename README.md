# Data Pilot

Painel de vendas em Python que também conversa: você pergunta em português e um modelo de linguagem escolhe qual cálculo executar. **O Python calcula, a IA só explica.**

Projeto do desafio "Data Pilot - Análise Inteligente de Dados com Agentes de IA" (DIO).

![Painel de vendas](prints/painel.jpg)

## De onde vêm os dados

Os dados são **fictícios**, gerados pelo script `gerar_dados.py` com semente fixa. São 225 linhas de vendas de 2025, com problemas propositais para praticar a limpeza: status escritos de formas diferentes, datas inválidas e linhas duplicadas.

## O que o projeto faz

- **Limpeza:** converte datas, padroniza o status, remove duplicadas e calcula a receita.
- **Painel:** receita total, pedidos, ticket médio, clientes únicos, taxa de cancelamento, receita por mês e filtro por categoria.
- **Conversa:** chat com function calling pelo OpenRouter, sem framework de agentes.

Receita, pedidos, ticket médio e clientes consideram apenas pedidos concluídos.

## Como instalar e rodar

Requer Python 3.13. No Windows (PowerShell), dentro da pasta do projeto:

```powershell
py -3.13 -m pip install -r requirements.txt
```

```powershell
Copy-Item .env.example .env
```

Abra o `.env` e preencha `OPENROUTER_API_KEY` com uma chave criada em <https://openrouter.ai/keys>. O painel funciona sem a chave; só o chat precisa dela.

```powershell
py -3.13 preprocess.py
```

```powershell
py -3.13 -m streamlit run app.py
```

O app abre em <http://localhost:8502> (porta definida em `.streamlit/config.toml`). Rode o comando de dentro da pasta do projeto, onde está o `.env`.

## Ferramentas que o modelo pode chamar

Todas aceitam `categoria`, `cidade`, `data_inicio` e `data_fim` (opcionais).

| Ferramenta | Retorna |
| --- | --- |
| `receita_total` | Faturamento dos pedidos concluídos |
| `total_pedidos` | Quantidade de vendas, avisando quantas foram canceladas |
| `ticket_medio` | Valor médio por pedido |
| `clientes_unicos` | Clientes diferentes que compraram |
| `taxa_cancelamento` | Percentual de pedidos cancelados |
| `cancelamento_por_mes` | Taxa de cancelamento mês a mês |
| `receita_por_mes` | Receita mês a mês |
| `receita_por_cidade` | Valor vendido em cada cidade |
| `top_cidades` | As 5 cidades que mais vendem |

## Melhorias que escolhi

- Gráfico e ferramenta com as **5 cidades que mais vendem**.
- Ao **clicar numa cidade** do gráfico, ela ganha destaque e mostra os próprios indicadores.
- Gráfico da **taxa de cancelamento por mês**, que aparece ao selecionar uma categoria e passa a mostrar só a cidade clicada no ranking. Um segundo clique na mesma barra desmarca.
- **Idioma** da tela em português ou inglês.
- **Exportação em Excel** (resumo e vendas filtradas) e em **CSV**.
- **Tema visual** próprio, definido em `.streamlit/config.toml`.
- Filtro por **período** e por **cidade** nas perguntas do chat.
- Ferramenta que **separa as vendas por cidade**.
- O chat encontra categorias e cidades **sem acento** e avisa quando a venda foi **cancelada**, em vez de responder que não houve.
- Gráficos travados, para não arrastar nem dar zoom sem querer.

## Estrutura

```
├── app.py            # interface Streamlit
├── llm.py            # chat e ferramentas
├── metrics.py        # cálculos
├── preprocess.py     # limpeza dos dados
├── gerar_dados.py    # gera data/sales.csv
├── data/sales.csv    # dados brutos
└── prints/           # capturas de tela
```

## Limitações

- O modelo gratuito tem limite de uso e às vezes falha ou escolhe a ferramenta errada.
- Linhas com data inválida entram nos totais, mas ficam fora do gráfico mensal e dos filtros por período.
