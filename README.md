# Análise Financeira de Faturas de Cartão de Crédito

Script em Python que lê os lançamentos de faturas de cartão de crédito (CSV) e imprime no terminal um relatório com estatísticas descritivas, distribuição dos gastos e estimativa de compromissos futuros (parcelas a vencer).

Pode ser usado de duas formas:

- **Linha de comando**: `analise_financeira.py`
- **Notebook**: `main.ipynb`, que concatena vários CSVs de uma pasta e roda o mesmo relatório.

## O que o relatório mostra

| Seção | Conteúdo |
|---|---|
| Resumo geral | Total, média (ticket médio), mediana, mínimo/máximo, amplitude, variância, desvio padrão, coeficiente de variação e distância média-mediana, cada um com interpretação em texto |
| Quartis e outliers | Q1, Q2, Q3, IQR e limites de outliers (método de Tukey: Q1 − 1,5·IQR e Q3 + 1,5·IQR) |
| Forma da distribuição | Assimetria e curtose (em excesso), com classificação |
| À vista x parcelado | Quantidade, total e percentual de cada grupo |
| Gastos por categoria | Total e percentual por categoria, do maior para o menor |
| Top 10 estabelecimentos | Quantidade de lançamentos e total gasto |
| Gastos mensais | Total, quantidade e ticket médio por mês (meses sem lançamento aparecem zerados) |
| Outliers | Lançamentos fora dos limites, agrupados por estabelecimento |
| Assinaturas | Soma por estabelecimento na categoria `Assinaturas e serviços digitais` |
| Encargos | Total das categorias que contêm "juros" (juros, multas, IOF) |
| Compromissos futuros | Compras parceladas em aberto, parcelas restantes e valor restante estimado |

## Estrutura do projeto

```
.
├── analise_financeira.py   # carregamento, preparação, estatísticas e relatório
├── main.ipynb              # notebook: concatena vários CSVs e roda o relatório
└── faturas/                # pasta com os CSVs (usada pelo notebook)
```

> O notebook espera a pasta `faturas` um nível acima dele (`../faturas`). Ajuste a variável `pasta` na primeira célula se a sua estrutura for diferente.

## Requisitos

- Python 3.10 ou superior
- Bibliotecas: `pandas`, `numpy`, `chardet`

```bash
pip install pandas numpy chardet
```

Para usar o notebook, instale também o Jupyter (`pip install jupyter` ou use a extensão do VS Code).

## Formato do CSV

O arquivo deve ter estas colunas (os nomes são normalizados para minúsculas e sem espaços nas pontas):

| Coluna | Descrição | Exemplo |
|---|---|---|
| `data` | Data do lançamento, no formato `dd/mm/aaaa` | `05/12/2026` |
| `estabelecimento` | Nome do estabelecimento | `SPOTIFY` |
| `categoria` | Categoria do gasto | `Lazer e cultura` |
| `avista_parcelado` | `À vista` ou `Parcelado N/T` (parcela atual / total) | `Parcelado 3/10` |
| `valor` | Valor em reais, com ponto decimal | `40.90` |

Exemplo:

```csv
data;estabelecimento;categoria;avista_parcelado;valor
05/12/2026;SPOTIFY;Assinaturas e serviços digitais;À vista;40.90
10/12/2026;LOJA EXEMPLO;Vestuário e acessórios;Parcelado 2/3;104.40
```

O **encoding** (via `chardet`) e o **separador** (`;`, `,`, tab ou `|`, via `csv.Sniffer`) são detectados automaticamente.

## Como usar

### Pela linha de comando

```bash
python analise_financeira.py caminho/para/fatura.csv
```

Opções:

| Argumento | Descrição |
|---|---|
| `csv` | Caminho do arquivo CSV de lançamentos |
| `--sem-limpar` | Não limpa a tela do terminal antes de executar |

> **Atenção:** o caminho padrão definido no script (`ARQUIVO_PADRAO`) aponta para uma pasta, não para um arquivo. Por isso, informe sempre o caminho do CSV ao rodar o script.

### Pelo notebook

1. Coloque os CSVs das faturas na pasta `faturas/`.
2. Abra o `main.ipynb` e execute as células em ordem.

A primeira célula lê todos os `*.csv` da pasta, concatena em um único DataFrame e prepara os dados. A segunda executa `imprimir_relatorio(df)`.

## Como funciona

1. **`carregar_dados`**: detecta encoding e separador, lê o CSV e valida as colunas obrigatórias.
2. **`preparar_dados`**:
   - converte `data` e `valor` (linhas inválidas são descartadas com aviso);
   - mantém valores negativos (estornos/créditos) e avisa;
   - extrai `parcela_atual` e `total_parcelas` do texto `Parcelado N/T`;
   - padroniza o nome do estabelecimento: maiúsculas, remoção de prefixos de intermediadores de pagamento (`EBN`, `DM`, `DL`, `PG`, `APP`, `CP`, `MP`, `VMT`) e de códigos numéricos no final.
3. **`calcular_estatisticas`**: calcula as medidas descritivas e as classificações em texto. Variância e desvio padrão são **populacionais** (`ddof=0`).
4. **`calcular_compromissos`**: para cada compra parcelada, usa a última parcela já lançada e estima o valor restante como `valor_da_parcela × parcelas_restantes`.
5. **`imprimir_relatorio`**: imprime todas as seções no terminal.

### Faixas de interpretação

**Coeficiente de variação (CV)**

| CV | Classificação |
|---|---|
| < 10% | variabilidade muito baixa |
| 10% a 20% | baixa |
| 20% a 35% | moderada |
| 35% a 50% | alta |
| ≥ 50% | muito alta |

**Distância média-mediana**

| Distância | Classificação |
|---|---|
| ≤ 10% | tendência à simetria; média confiável |
| 10% a 25% | assimetria leve/moderada |
| > 25% | assimetria considerável; a mediana pode ser mais representativa |

**Assimetria e curtose (excesso)**

| Medida | Faixa | Classificação |
|---|---|---|
| Assimetria | > 1 | positiva alta |
| | 0,5 a 1 | positiva moderada |
| | −0,5 a 0,5 | aproximadamente simétrica |
| | −1 a −0,5 | negativa moderada |
| | < −1 | negativa alta |
| Curtose | < −0,5 | platicúrtica |
| | −0,5 a 0,5 | mesocúrtica |
| | > 0,5 | leptocúrtica |

## Limitações

- O valor restante das parcelas é uma **estimativa**: assume que as parcelas futuras têm o mesmo valor da última lançada.
- A separação entre compras parceladas usa estabelecimento, total de parcelas e valor; duas compras idênticas na mesma loja podem ser agrupadas como uma só.
- As assinaturas dependem da categoria exata `Assinaturas e serviços digitais`.
- Os encargos são identificados por categorias que contenham a palavra "juros".
- Os dados das faturas são pessoais: evite versionar os CSVs (adicione `faturas/` ao `.gitignore`).