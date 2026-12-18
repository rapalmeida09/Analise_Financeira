# =============================================================================
# ANÁLISE FINANCEIRA DE FATURAS DE CARTÃO DE CRÉDITO
# -----------------------------------------------------------------------------
# Lê o CSV de lançamentos e imprime no terminal um relatório com:
#   - estatísticas descritivas (média, mediana, desvio, quartis, outliers...)
#   - forma da distribuição (assimetria e curtose)
#   - gastos à vista x parcelado
#   - gastos por categoria, por estabelecimento e por mês
#   - assinaturas, encargos e compromissos futuros (parcelas a vencer)
#
# Colunas esperadas no CSV:
#   data ; estabelecimento ; categoria ; avista_parcelado ; valor
# =============================================================================
# pip install pandas numpy chardet
# ----------------------------- IMPORTAÇÕES -----------------------------------
import os              # usado para executar o comando "clear" (limpar o terminal)
import sys
import numpy as np     # cálculos numéricos e estatísticos sobre arrays
import pandas as pd    # leitura do CSV e manipulação de tabelas (DataFrame)
import chardet         # detecta automaticamente o encoding do arquivo
import csv             # contém o Sniffer, que detecta o separador do CSV


# =============================================================================
# FUNÇÕES AUXILIARES
# =============================================================================

# FUNÇÃO PARA DETECTAR ENCODING E SEPARADOR DE UM ARQUIVO CSV
def detectar_encoding_sep(caminho_arquivo, amostra_bytes=50000):
    # pip install chardet
    # Abre o arquivo em modo binário ('rb') e lê só uma amostra do início;
    # isso é suficiente para descobrir encoding e separador sem ler tudo.
    with open(caminho_arquivo, 'rb') as f:
        conteudo = f.read(amostra_bytes)

    # O chardet analisa os bytes e devolve um dicionário com o encoding provável
    # (ex.: {'encoding': 'UTF-8-SIG', 'confidence': 1.0, ...})
    encoding_info = chardet.detect(conteudo)
    encoding = encoding_info["encoding"]

    # Converte os bytes em texto usando o encoding detectado.
    # errors="ignore" evita erro se a amostra cortar um caractere ao meio.
    texto = conteudo.decode(encoding, errors="ignore")

    # O Sniffer examina o texto e deduz o "dialeto" do CSV (separador, aspas...).
    # delimiters=... restringe os candidatos para ele não escolher um caractere errado.
    sniffer = csv.Sniffer()
    dialect = sniffer.sniff(texto, delimiters=";,\t|")
    sep = dialect.delimiter

    # Devolve os dois valores para serem usados no pd.read_csv
    return encoding, sep


# FUNÇÃO PARA CLASSIFICAR A DISTÂNCIA ENTRE A MÉDIA E A MEDIANA
def classificar_distancia(distancia):
    """Classifica a distância percentual entre média e mediana (apostila)."""
    # Se a distância não pôde ser calculada (média zero), avisa e encerra
    if pd.isna(distancia):
        return "não calculável (média zero)"
    # Até 10%: média e mediana são parecidas -> dados mais simétricos
    if distancia <= 10:
        return "tendência à simetria; média confiável"
    # Entre 10% e 25%: assimetria leve/moderada
    if distancia <= 25:
        return "assimetria leve/moderada; média ainda razoável"
    # Acima de 25%: a média está muito distorcida por valores extremos
    return "assimetria considerável; mediana pode ser mais representativa"


# FUNÇÃO PARA CLASSIFICAR O COEFICIENTE DE VARIAÇÃO
def classificar_cv(cv):
    """Classifica o coeficiente de variação (faixas didáticas da apostila)."""
    # CV = desvio padrão / média * 100; mede a dispersão relativa dos dados
    if pd.isna(cv):
        return "não calculável"
    # Quanto maior o CV, mais os valores variam em relação à média
    if cv < 10:
        return "variabilidade muito baixa"
    if cv < 20:
        return "variabilidade baixa"
    if cv < 35:
        return "variabilidade moderada"
    if cv < 50:
        return "variabilidade alta"
    return "variabilidade muito alta"


# FUNÇÃO PARA CLASSIFICAR A ASSIMETRIA E A CURTOSE
def forma_distribuicao(assim, curt):
    """Classifica assimetria e curtose conforme as tabelas da apostila."""

    # ASSIMETRIA (skewness): indica para que lado a "cauda" da distribuição se alonga
    if assim > 1:
        txt_assim = "assimetria positiva alta (cauda longa à direita)"
    elif assim >= 0.5:
        txt_assim = "assimetria positiva moderada"
    elif assim > -0.5:
        txt_assim = "aproximadamente simétrica"
    elif assim >= -1:
        txt_assim = "assimetria negativa moderada"
    else:
        txt_assim = "assimetria negativa alta (cauda longa à esquerda)"

    # CURTOSE (excesso): indica o "peso" das caudas (quantidade de valores extremos)
    if curt < -0.5:
        txt_curt = "platicúrtica (caudas mais leves)"
    elif curt <= 0.5:
        txt_curt = "mesocúrtica (caudas próximas da normal)"
    else:
        txt_curt = "leptocúrtica (caudas mais pesadas, mais outliers)"

    # Devolve um dicionário com os números e as interpretações em texto
    return {
        "assimetria": assim,
        "interpretacao_assimetria": txt_assim,
        "curtose_excesso": curt,
        "interpretacao_curtose": txt_curt,
    }


# =============================================================================
# BLOCO 1 - CARREGAMENTO E PREPARAÇÃO DOS DADOS
# =============================================================================

# try/except: se algo falhar na leitura, mostra a mensagem de erro e a linha
try:
    # Limpa a tela do terminal antes de começar (funciona em Linux/macOS)
    os.system("cls" if os.name == "nt" else "clear")
    # Cabeçalho visual da etapa
    print("\n" + "=" * 60)
    print("CARREGANDO DADOS DO ARQUIVO CSV")
    print("=" * 60)

    # Caminho do arquivo (mesma pasta do script)
    ENDERECO_DADOS = './Fatura_dezembro.csv'

    # Descobre encoding e separador automaticamente
    encoding, sep = detectar_encoding_sep(ENDERECO_DADOS)

    # Lê o CSV para um DataFrame (tabela) usando o que foi detectado
    df = pd.read_csv(ENDERECO_DADOS, sep=sep, encoding=encoding)

    # Padroniza os nomes das colunas: remove espaços nas pontas e passa para minúsculas.
    # Assim "Data", " data" e "DATA" viram todos "data".
    # Colunas esperadas: data;estabelecimento;categoria;avista_parcelado;valor
    df.columns = df.columns.str.strip().str.lower()

    print(f"Dados carregados com sucesso! \nEncoding: {encoding}, Separador: '{sep}'")
    print(f"Lançamentos carregados: {len(df)}")

    # Converte "data" (texto) para datetime, informando o formato dia/mês/ano.
    # Obs.: a data representa o mês da fatura, por isso o dia é sempre 01.
    df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y")

    # Garante que "valor" seja numérico; o que não for número vira NaN (errors="coerce")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    # Mostra o período coberto pelos dados (menor e maior data, no formato mês/ano)
    print(f"Período: {df['data'].min():%m/%Y} a {df['data'].max():%m/%Y}\n")

    # Extrai número da parcela atual e total de parcelas do texto da coluna
    # "avista_parcelado". Exemplo: "Parcelado 3/10" -> atual = 3, total = 10.
    # Linhas "À vista" não casam com a expressão e ficam com NaN.
    parcelas = df["avista_parcelado"].str.extract(r"Parcelado\s+(\d+)/(\d+)")
    df["parcela_atual"] = pd.to_numeric(parcelas[0])    # 1º grupo da regex
    df["total_parcelas"] = pd.to_numeric(parcelas[1])   # 2º grupo da regex

    # Coluna booleana: True se o lançamento é parcelado (tem parcela_atual)
    df["parcelado"] = df["parcela_atual"].notna()

    # --- Limpeza do nome do estabelecimento -----------------------------------
    # Expressão regular que identifica prefixos de intermediadores de pagamento
    # no início do nome (ex.: "PG *LOJA", "MP *LOJA", "EBN * LOJA")
    PREFIXOS_ESTABELECIMENTO = r"^(EBN|DM|DL|PG|APP|CP|MP|VMT)\s*\*\s*"

    # Passo 1: tudo em maiúsculas e sem espaços nas pontas (padroniza o texto)
    s = df["estabelecimento"].str.upper().str.strip()
    # Passo 2: remove o prefixo do intermediador
    s = s.str.replace(PREFIXOS_ESTABELECIMENTO, "", regex=True)
    # Passo 3: remove códigos numéricos no final do nome, ex.: " P4762"
    s = s.str.replace(r"\s+[A-Z]?\d{3,}$", "", regex=True)
    # Passo 4: troca múltiplos espaços por um só e tira espaços das pontas
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()

    # Grava o nome já limpo de volta na coluna original
    df["estabelecimento"] = s

except Exception as e:
    # Mostra qual foi o erro e em que linha do script ele aconteceu
    print(f"Erro ao carregar os dados: {e}")
    print(f'Linha: {e.__traceback__.tb_lineno}')
    sys.exit(1)


# =============================================================================
# BLOCO 2 - CÁLCULO DAS ESTATÍSTICAS DESCRITIVAS
# =============================================================================
try:
    # Converte a coluna "valor" em um array numpy (mais rápido para cálculos)
    valor_array = df["valor"].to_numpy()

    # --- Medidas básicas -------------------------------------------------------
    quantidade = len(valor_array)        # número de lançamentos
    total = np.sum(valor_array)          # soma de todos os gastos
    minimo = np.min(valor_array)         # menor lançamento
    maximo = np.max(valor_array)         # maior lançamento

    # Amplitude total: diferença entre o maior e o menor valor
    amplitude_total = maximo - minimo

    # --- Medidas de tendência central e dispersão ------------------------------
    media = np.mean(valor_array)            # média aritmética (ticket médio)
    mediana = np.median(valor_array)        # valor central (separa 50% / 50%)
    desvio_padrao = np.std(valor_array)     # desvio padrão populacional (ddof=0)

    # Distância percentual entre média e mediana: |média - mediana| / média * 100.
    # Se a média for ~0, evita divisão por zero e devolve NaN.
    distancia_media_mediana = (
        np.abs(media - mediana) / media * 100 if not np.isclose(media, 0) else np.nan
    )

    # Coeficiente de variação: desvio padrão relativo à média, em %
    cv = desvio_padrao / np.abs(media) * 100 if media != 0 else np.nan

    # Variância: média dos quadrados dos desvios (= desvio padrão ao quadrado)
    variancia = np.var(valor_array)

    # --- Quartis e limites para outliers (método de Tukey / IQR) ---------------
    # Q1 = 25% dos valores abaixo; Q2 = mediana; Q3 = 75% dos valores abaixo
    q1, q2, q3 = np.percentile(valor_array, [25, 50, 75])
    iqr = q3 - q1                           # intervalo interquartil
    limite_inferior = q1 - 1.5 * iqr        # abaixo disso = outlier inferior
    limite_superior = q3 + 1.5 * iqr        # acima disso = outlier superior

    # --- Forma da distribuição (calculada via pandas) --------------------------
    assimetria = pd.Series(valor_array).skew()       # assimetria (skewness)
    curtose = pd.Series(valor_array).kurtosis()      # curtose em excesso (normal = 0)

    # --- Classificações em texto usando as funções auxiliares ------------------
    classificacao_distancia = classificar_distancia(distancia_media_mediana)
    classificacao_cv = classificar_cv(cv)
    classificacao_forma_dist = forma_distribuicao(assimetria, curtose)

except Exception as e:
    print(f"Erro ao processar os dados: {e}")
    print(f'Linha: {e.__traceback__.tb_lineno}')
    sys.exit(1)


# =============================================================================
# BLOCO 3 - GERAÇÃO DO RELATÓRIO NO TERMINAL
# =============================================================================
try:
    # ------------------------- RESUMO GERAL ------------------------------------
    print("=" * 60)
    print("RESUMO GERAL")
    print("=" * 60)
    print(f"Total gasto: R$ {total:.2f}")
    print(f"Média (ticket médio): R$ {media:.2f}")
    print(f"Mediana: R$ {mediana:.2f}")
    print(f"Mínimo - Máximo: R$ {minimo:.2f} - R$ {maximo:.2f}")
    print(f"Amplitude total: R$ {amplitude_total:.2f}")
    print(f"Variância: R$ {variancia:.2f}")
    print(f"Desvio padrão: R$ {desvio_padrao:.2f}")
    print(f"Coef. de variação: {cv:.2f}% ({classificacao_cv})")
    print(f"Distância média-mediana: {distancia_media_mediana:.2f}% ({classificacao_distancia})")

    # ------------------------- QUARTIS E OUTLIERS ------------------------------
    print("\n" + "=" * 60)
    print("QUARTIS E OUTLIERS")
    print("=" * 60)
    print(f"Quartis: Q1 = R$ {q1:.2f}, Q2 = R$ {q2:.2f}, Q3 = R$ {q3:.2f}")
    print(f"Intervalo interquartil (IQR): R$ {iqr:.2f}")
    print(f"Limite inferior para outliers: R$ {limite_inferior:.2f}")
    print(f"Limite superior para outliers: R$ {limite_superior:.2f}")
    # Conta quantos valores estão fora dos limites (True conta como 1 no np.sum)
    print(f"Outliers encontrados: {np.sum((valor_array < limite_inferior) | (valor_array > limite_superior))}")

    # ------------------------- FORMA DA DISTRIBUIÇÃO ---------------------------
    print("\n" + "=" * 60)
    print("FORMA DA DISTRIBUIÇÃO")
    print("=" * 60)
    print(f"Assimetria: {assimetria:.4f} ({classificacao_forma_dist['interpretacao_assimetria']})")
    print(f"Curtose (excesso): {curtose:.4f} ({classificacao_forma_dist['interpretacao_curtose']})")

    # ------------------------- À VISTA x PARCELADO -----------------------------
    print("\n" + "=" * 60)
    print("À VISTA x PARCELADO")
    print("=" * 60)

    # Total geral usado como base para calcular os percentuais
    total_geral = df["valor"].sum()

    # Percorre dois grupos: à vista (~parcelado = NÃO parcelado) e parcelado.
    # "mascara" é uma série True/False usada para filtrar as linhas do grupo.
    for nome, mascara in [("À vista", ~df["parcelado"]), ("Parcelado", df["parcelado"])]:
        grupo = df.loc[mascara, "valor"]                 # valores só desse grupo
        qtd = len(grupo)                                 # quantidade de lançamentos
        total_grupo = grupo.sum()                        # soma do grupo
        # Percentual do grupo sobre o total geral (evita divisão por zero)
        percentual = (total_grupo / total_geral * 100) if total_geral else 0
        # :<10 alinha à esquerda em 10 caracteres; :>4 alinha à direita em 4
        print(f"{nome:<10} {qtd:>4} lanç. | R$ {total_grupo:.2f} ({percentual:.1f}%)")

    # ------------------------- GASTOS POR CATEGORIA ----------------------------
    print("\n" + "=" * 60)
    print("GASTOS POR CATEGORIA")
    print("=" * 60)

    # Agrupa por categoria, soma os valores e ordena do maior para o menor
    gastos_categoria = (
        df.groupby("categoria")["valor"]
        .sum()
        .sort_values(ascending=False)
    )

    # Imprime cada categoria com o valor e o percentual sobre o total
    for categoria, total_cat in gastos_categoria.items():
        percentual = (total_cat / total_geral) * 100
        print(f"{categoria:<35} R$ {total_cat:>10.2f} ({percentual:5.1f}%)")

    # ------------------------- TOP 10 ESTABELECIMENTOS -------------------------
    print("\n" + "=" * 60)
    print("TOP 10 ESTABELECIMENTOS")
    print("=" * 60)

    # Agrupa por estabelecimento calculando quantidade (count) e total (sum),
    # ordena pelo total (maior primeiro) e mantém só os 10 primeiros
    por_estab = (
        df.groupby("estabelecimento")["valor"]
        .agg(quantidade="count", total="sum")
        .sort_values("total", ascending=False)
        .head(10)
    )

    print(por_estab.round(2))

    # ------------------------- GASTOS MENSAIS ----------------------------------
    print("\n" + "=" * 60)
    print("GASTOS MENSALMENTE")
    print("=" * 60)

    # Agrupa por mês (período AAAA-MM) e calcula total e quantidade de lançamentos
    mensal = (
        df.groupby(df["data"].dt.to_period("M"))["valor"]
        .agg(total="sum", quantidade="count")
    )

    # Cria o intervalo completo de meses, do primeiro ao último, para que meses
    # sem nenhum lançamento também apareçam (preenchidos com 0)
    idx = pd.period_range(mensal.index.min(), mensal.index.max(), freq="M")
    mensal = mensal.reindex(idx, fill_value=0)

    # Ticket médio do mês = total / quantidade (fillna(0) cobre meses sem lançamento)
    mensal["ticket_medio"] = (mensal["total"] / mensal["quantidade"]).fillna(0)

    # Formata o índice como "mm/aaaa" e dá um nome a ele
    mensal.index = mensal.index.strftime("%m/%Y")
    mensal.index.name = "mes"

    print(mensal.round(2))

    # ------------------------- OUTLIERS ----------------------------------------
    print("\n" + "=" * 60)
    print("OUTLIERS")
    print("=" * 60)

    # Seleciona os lançamentos fora dos limites calculados no Bloco 2
    outliers = df[(df["valor"] < limite_inferior) | (df["valor"] > limite_superior)].copy()

    # Marca o tipo do outlier: "superior" por padrão, "inferior" se abaixo do limite
    outliers["tipo"] = "superior"
    outliers.loc[outliers["valor"] < limite_inferior, "tipo"] = "inferior"

    # Agrupa os outliers por estabelecimento (quantidade e total) e ordena pelo total
    agrupado = (
        outliers.groupby("estabelecimento")["valor"]
        .agg(quantidade="count", total="sum")
        .sort_values("total", ascending=False)
    )

    # iterrows() percorre linha a linha: o índice é o estabelecimento
    for estabelecimento, linha in agrupado.iterrows():
        print(f"{estabelecimento:<30} | {int(linha['quantidade']):>3} lanç. | R$ {linha['total']:.2f}")

    # ------------------------- ASSINATURAS -------------------------------------
    print("\n" + "=" * 60)
    print("ASSINATURAS")
    print("=" * 60)

    # Filtra a categoria de assinaturas, mantém só estabelecimento e valor,
    # soma por estabelecimento e ordena do maior para o menor
    print(
        df.loc[
            df["categoria"] == "Assinaturas e serviços digitais",
            ["estabelecimento", "valor"]
        ].groupby("estabelecimento").sum().sort_values("valor", ascending=False)
    )

    # ------------------------- ENCARGOS ----------------------------------------
    print("\n" + "=" * 60)
    print("ENCARGOS")
    print("=" * 60)

    # Seleciona categorias que contenham "Juros" (juros, multas e IOF).
    # case=False ignora maiúsculas/minúsculas; na=False trata vazios como não-casamento.
    enc = df[df["categoria"].str.contains("Juros", case=False, na=False)]
    print(f"Total em encargos: R$ {enc['valor'].sum():.2f} ({len(enc)} lançamentos)")

    # ------------------------- COMPROMISSOS FUTUROS ----------------------------
    print("\n" + "=" * 60)
    print("COMPROMISSOS FUTUROS (estimativa)")
    print("=" * 60)

    # Só os lançamentos parcelados
    parcelados = df[df["parcelado"]].copy()

    # Para cada compra (estabelecimento + total de parcelas), pega a ÚLTIMA parcela
    # já lançada: ordena por parcela_atual e usa tail(1) em cada grupo.
    comp = (
        parcelados.sort_values("parcela_atual")
        .groupby(["estabelecimento", "total_parcelas"])
        .tail(1)
        .copy()
    )

    # Parcelas que ainda faltam = total de parcelas - parcela atual
    comp["parcelas_restantes"] = comp["total_parcelas"] - comp["parcela_atual"]

    # Mantém só as compras que ainda têm parcelas a pagar
    comp = comp[comp["parcelas_restantes"] > 0].copy()

    # Valor restante estimado = valor da última parcela * parcelas restantes
    comp["valor_restante"] = comp["valor"] * comp["parcelas_restantes"]

    # Organiza a tabela final: escolhe colunas, renomeia "valor" para
    # "valor_parcela", ordena pelo maior valor restante e refaz o índice (0, 1, 2...)
    comp = (
        comp[["estabelecimento", "parcela_atual", "total_parcelas", "parcelas_restantes", "valor", "valor_restante"]]
        .rename(columns={"valor": "valor_parcela"})
        .sort_values("valor_restante", ascending=False)
        .reset_index(drop=True)
    )

    print(f"Compras parceladas em aberto: {len(comp)}")
    print(comp.round(2))
    print(f"Total estimado a pagar: R$ {comp['valor_restante'].sum():.2f}")

except Exception as e:
    # Qualquer erro na montagem do relatório é mostrado com a linha de origem
    print(f"Erro ao exibir relatório: {e}")
    print(f'Linha: {e.__traceback__.tb_lineno}')
    sys.exit(1)