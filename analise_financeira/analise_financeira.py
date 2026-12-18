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
#
# Uso:
#   python analise_financeira.py [caminho_do_csv] [--sem-limpar]
# =============================================================================
# pip install pandas numpy chardet
# ----------------------------- IMPORTAÇÕES -----------------------------------
import argparse        # lê o caminho do CSV e opções passados na linha de comando
import csv             # contém o Sniffer, que detecta o separador do CSV
import os              # escolhe o comando de limpar a tela conforme o sistema
import sys             # acesso ao terminal (isatty) e encerramento com código de erro
from pathlib import Path  # manipula caminhos de arquivo de forma independente do SO

import numpy as np     # cálculos numéricos e estatísticos sobre arrays
import pandas as pd    # leitura do CSV e manipulação de tabelas (DataFrame)
import chardet         # detecta automaticamente o encoding do arquivo


# =============================================================================
# CONSTANTES
# =============================================================================
COLUNAS_OBRIGATORIAS = [
    "data", "estabelecimento", "categoria", "avista_parcelado", "valor"
]
PREFIXOS_ESTABELECIMENTO = r"^(EBN|DM|DL|PG|APP|CP|MP|VMT)\s*\*\s*"
CATEGORIA_ASSINATURAS = "Assinaturas e serviços digitais"
SEPARADORES_CANDIDATOS = ";,\t|"

# Caminho padrão: pasta acima de onde o script está (a pasta do projeto)
ARQUIVO_PADRAO = Path(__file__).resolve().parent.parent / ""

COLUNAS_COMPROMISSOS = [
    "estabelecimento", "parcela_atual", "total_parcelas",
    "parcelas_restantes", "valor_parcela", "valor_restante",
]


# =============================================================================
# FUNÇÕES AUXILIARES
# =============================================================================

# FUNÇÃO PARA DETECTAR ENCODING E SEPARADOR DE UM ARQUIVO CSV
def detectar_encoding_sep(caminho_arquivo: Path, amostra_bytes: int = 50000) -> tuple[str, str]:
    # Abre o arquivo em modo binário ('rb') e lê só uma amostra do início;
    # isso é suficiente para descobrir encoding e separador sem ler tudo.
    with open(caminho_arquivo, "rb") as f:
        conteudo = f.read(amostra_bytes)

    if not conteudo:
        raise ValueError(f"O arquivo '{caminho_arquivo}' está vazio.")

    # O chardet analisa os bytes e devolve um dicionário com o encoding provável
    # (ex.: {'encoding': 'UTF-8-SIG', 'confidence': 1.0, ...}).
    # Se ele não tiver certeza (encoding None), usa UTF-8 com BOM como padrão.
    encoding = chardet.detect(conteudo).get("encoding") or "utf-8-sig"

    # Converte os bytes em texto usando o encoding detectado.
    # errors="ignore" evita erro se a amostra cortar um caractere ao meio.
    texto = conteudo.decode(encoding, errors="ignore")

    # O Sniffer examina o texto e deduz o "dialeto" do CSV (separador, aspas...).
    # delimiters=... restringe os candidatos para ele não escolher um caractere errado.
    # Se ele não conseguir decidir (ex.: arquivo de uma coluna), usa o candidato
    # mais frequente na primeira linha.
    try:
        sep = csv.Sniffer().sniff(texto, delimiters=SEPARADORES_CANDIDATOS).delimiter
    except csv.Error:
        primeira_linha = texto.splitlines()[0] if texto.splitlines() else ""
        sep = max(SEPARADORES_CANDIDATOS, key=primeira_linha.count)

    # Devolve os dois valores para serem usados no pd.read_csv
    return encoding, sep


# FUNÇÃO PARA CLASSIFICAR A DISTÂNCIA ENTRE A MÉDIA E A MEDIANA
def classificar_distancia(distancia: float) -> str:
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
def classificar_cv(cv: float) -> str:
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
def forma_distribuicao(assim: float, curt: float) -> dict:
    """Classifica assimetria e curtose conforme as tabelas da apostila."""

    # ASSIMETRIA (skewness): indica para que lado a "cauda" da distribuição se alonga.
    # O pd.isna trata amostras muito pequenas (menos de 3 valores), em que o
    # pandas devolve NaN; sem isso, as comparações com NaN cairiam no else.
    if pd.isna(assim):
        txt_assim = "não calculável (amostra pequena)"
    elif assim > 1:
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
    if pd.isna(curt):
        txt_curt = "não calculável (amostra pequena)"
    elif curt < -0.5:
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

def carregar_dados(caminho: Path) -> pd.DataFrame:
    """Lê o CSV, padroniza os nomes das colunas e valida as colunas obrigatórias."""
    # Cabeçalho visual da etapa
    print("\n" + "=" * 60)
    print("CARREGANDO DADOS DO ARQUIVO CSV")
    print("=" * 60)

    if not caminho.is_file():
        raise FileNotFoundError(f"Arquivo CSV não encontrado: {caminho}")

    # Descobre encoding e separador automaticamente
    encoding, sep = detectar_encoding_sep(caminho)

    # Lê o CSV para um DataFrame (tabela) usando o que foi detectado
    df = pd.read_csv(caminho, sep=sep, encoding=encoding)

    # Padroniza os nomes das colunas: remove espaços nas pontas e passa para minúsculas.
    # Assim "Data", " data" e "DATA" viram todos "data".
    df.columns = df.columns.str.strip().str.lower()

    # Valida a estrutura antes de qualquer cálculo, com mensagem amigável
    faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]
    if faltantes:
        raise ValueError(
            f"Colunas obrigatórias ausentes no CSV: {', '.join(faltantes)}. "
            f"Colunas encontradas: {list(df.columns)}"
        )

    print(f"Dados carregados com sucesso! \nEncoding: {encoding}, Separador: '{sep}'")
    print(f"Lançamentos carregados: {len(df)}")

    return df


def preparar_dados(df: pd.DataFrame) -> pd.DataFrame:
    """Converte tipos, extrai as parcelas e limpa os nomes dos estabelecimentos."""
    # Mantém apenas as colunas esperadas e trabalha sobre uma cópia,
    # para não modificar o DataFrame original de quem chamou a função
    df = df[COLUNAS_OBRIGATORIAS].copy()

    if df.empty:
        raise ValueError("O CSV não contém lançamentos.")

    # Converte "data" (texto) para datetime, informando o formato dia/mês/ano.
    # errors="coerce" transforma datas inválidas em NaT em vez de abortar.
    df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y", errors="coerce")

    # Garante que "valor" seja numérico; o que não for número vira NaN
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    # Linhas sem data ou sem valor numérico não podem entrar nas estatísticas:
    # avisa quantas são e as descarta.
    invalidos = df["data"].isna() | df["valor"].isna()
    if invalidos.any():
        print(f"AVISO: {int(invalidos.sum())} lançamento(s) descartado(s) "
              "por data ou valor inválido.")
        df = df[~invalidos].copy()
        if df.empty:
            raise ValueError("Nenhum lançamento válido após descartar datas/valores inválidos.")

    # Valores negativos (estornos/créditos) são mantidos, mas sinalizados
    negativos = int((df["valor"] < 0).sum())
    if negativos:
        print(f"AVISO: {negativos} lançamento(s) com valor negativo "
              "(estorno/crédito) mantido(s) na análise.")

    # Extrai número da parcela atual e total de parcelas do texto da coluna
    # "avista_parcelado". Exemplo: "Parcelado 3/10" -> atual = 3, total = 10.
    # A versão em minúsculas e sem espaços nas pontas aceita "parcelado 3/10",
    # "PARCELADO  3 / 10", etc. Linhas "À vista" não casam e ficam com NaN.
    texto_pagamento = df["avista_parcelado"].astype("string").str.strip().str.lower()
    parcelas = texto_pagamento.str.extract(r"parcelado\s+(\d+)\s*/\s*(\d+)")
    df["parcela_atual"] = pd.to_numeric(parcelas[0])    # 1º grupo da regex
    df["total_parcelas"] = pd.to_numeric(parcelas[1])   # 2º grupo da regex

    # Coluna booleana: True se o lançamento é parcelado (tem parcela_atual)
    df["parcelado"] = df["parcela_atual"].notna()

    # Qualquer texto que não seja "à vista" nem "parcelado N/T" é desconhecido:
    # avisa em vez de contar silenciosamente como à vista.
    eh_avista = (
        texto_pagamento
        .str.startswith(("à vista", "a vista", "avista"))
        .fillna(False)
        .astype(bool)
    )
    nao_reconhecidos = ~eh_avista & ~df["parcelado"]
    if nao_reconhecidos.any():
        print(f"AVISO: {int(nao_reconhecidos.sum())} lançamento(s) com "
              "'avista_parcelado' não reconhecido (tratado(s) como à vista):")
        print(df.loc[nao_reconhecidos, "avista_parcelado"].value_counts().to_string())

    # Preenche vazios em texto para que nenhum grupo desapareça nos groupby
    df["estabelecimento"] = df["estabelecimento"].fillna("NÃO INFORMADO").astype(str)
    df["categoria"] = df["categoria"].fillna("Não identificado").astype(str).str.strip()

    # --- Limpeza do nome do estabelecimento -----------------------------------
    # Expressão regular que identifica prefixos de intermediadores de pagamento
    # no início do nome (ex.: "PG *LOJA", "MP *LOJA", "EBN * LOJA")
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

    # Mostra o período coberto pelos dados (menor e maior data, no formato mês/ano)
    print(f"Período: {df['data'].min():%m/%Y} a {df['data'].max():%m/%Y}\n")

    return df


# =============================================================================
# BLOCO 2 - CÁLCULO DAS ESTATÍSTICAS DESCRITIVAS
# =============================================================================

def calcular_estatisticas(valores: np.ndarray) -> dict:
    """Calcula as estatísticas descritivas e as classificações em texto."""
    # Converte a entrada em array numpy float (mais rápido para cálculos)
    valor_array = np.asarray(valores, dtype=float)
    if valor_array.size == 0:
        raise ValueError("Não há valores para calcular estatísticas.")

    # --- Medidas básicas -------------------------------------------------------
    total = float(np.sum(valor_array))     # soma de todos os gastos
    minimo = float(np.min(valor_array))    # menor lançamento
    maximo = float(np.max(valor_array))    # maior lançamento

    # Amplitude total: diferença entre o maior e o menor valor
    amplitude_total = maximo - minimo

    # --- Medidas de tendência central e dispersão ------------------------------
    media = float(np.mean(valor_array))            # média aritmética (ticket médio)
    mediana = float(np.median(valor_array))        # valor central (separa 50% / 50%)
    desvio_padrao = float(np.std(valor_array))     # desvio padrão populacional (ddof=0)
    variancia = float(np.var(valor_array))         # desvio padrão ao quadrado

    # Distância percentual entre média e mediana: |média - mediana| / média * 100.
    # Se a média for ~0, evita divisão por zero e devolve NaN.
    distancia_media_mediana = (
        np.abs(media - mediana) / media * 100 if not np.isclose(media, 0) else np.nan
    )

    # Coeficiente de variação: desvio padrão relativo à média, em %
    cv = desvio_padrao / np.abs(media) * 100 if media != 0 else np.nan

    # --- Quartis e limites para outliers (método de Tukey / IQR) ---------------
    # Q1 = 25% dos valores abaixo; Q2 = mediana; Q3 = 75% dos valores abaixo
    q1, q2, q3 = np.percentile(valor_array, [25, 50, 75])
    iqr = float(q3 - q1)                          # intervalo interquartil
    limite_inferior = float(q1 - 1.5 * iqr)       # abaixo disso = outlier inferior
    limite_superior = float(q3 + 1.5 * iqr)       # acima disso = outlier superior
    fora_dos_limites = (valor_array < limite_inferior) | (valor_array > limite_superior)

    # --- Forma da distribuição (calculada via pandas) --------------------------
    assimetria = pd.Series(valor_array).skew()       # assimetria (skewness)
    curtose = pd.Series(valor_array).kurtosis()      # curtose em excesso (normal = 0)

    # --- Classificações em texto usando as funções auxiliares ------------------
    return {
        "quantidade": int(valor_array.size),
        "total": total,
        "minimo": minimo,
        "maximo": maximo,
        "amplitude_total": amplitude_total,
        "media": media,
        "mediana": mediana,
        "desvio_padrao": desvio_padrao,
        "variancia": variancia,
        "distancia_media_mediana": float(distancia_media_mediana),
        "cv": float(cv),
        "q1": float(q1),
        "q2": float(q2),
        "q3": float(q3),
        "iqr": iqr,
        "limite_inferior": limite_inferior,
        "limite_superior": limite_superior,
        "n_outliers": int(fora_dos_limites.sum()),
        "assimetria": float(assimetria),
        "curtose": float(curtose),
        "classificacao_distancia": classificar_distancia(distancia_media_mediana),
        "classificacao_cv": classificar_cv(cv),
        "classificacao_forma_dist": forma_distribuicao(assimetria, curtose),
    }


# =============================================================================
# BLOCO 3 - CÁLCULOS AUXILIARES DO RELATÓRIO
# =============================================================================

def calcular_compromissos(df: pd.DataFrame) -> pd.DataFrame:
    """Estima as parcelas ainda a pagar das compras parceladas em aberto."""
    # Só os lançamentos parcelados
    parcelados = df[df["parcelado"]].copy()
    if parcelados.empty:
        return pd.DataFrame(columns=COLUNAS_COMPROMISSOS)

    # Para cada compra (estabelecimento + total de parcelas + valor da parcela),
    # pega a ÚLTIMA parcela já lançada: ordena por parcela_atual (e pela data,
    # como critério de desempate) e usa tail(1) em cada grupo.
    # O valor entra na chave para não juntar duas compras diferentes na mesma
    # loja com o mesmo número de parcelas.
    comp = (
        parcelados.sort_values(["parcela_atual", "data"])
        .groupby(["estabelecimento", "total_parcelas", "valor"])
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
    return (
        comp[["estabelecimento", "parcela_atual", "total_parcelas", "parcelas_restantes", "valor", "valor_restante"]]
        .rename(columns={"valor": "valor_parcela"})
        .sort_values("valor_restante", ascending=False)
        .reset_index(drop=True)
    )


# =============================================================================
# BLOCO 4 - GERAÇÃO DO RELATÓRIO NO TERMINAL
# =============================================================================

def imprimir_relatorio(df: pd.DataFrame) -> None:
    """Imprime todas as seções do relatório no terminal."""
    est = calcular_estatisticas(df["valor"].to_numpy())

    # ------------------------- RESUMO GERAL ------------------------------------
    print("=" * 60)
    print("RESUMO GERAL")
    print("=" * 60)
    print(f"Total gasto: R$ {est['total']:.2f}")
    print(f"Média (ticket médio): R$ {est['media']:.2f}")
    print(f"Mediana: R$ {est['mediana']:.2f}")
    print(f"Mínimo - Máximo: R$ {est['minimo']:.2f} - R$ {est['maximo']:.2f}")
    print(f"Amplitude total: R$ {est['amplitude_total']:.2f}")
    print(f"Variância: R$ {est['variancia']:.2f}")
    print(f"Desvio padrão: R$ {est['desvio_padrao']:.2f}")
    print(f"Coef. de variação: {est['cv']:.2f}% ({est['classificacao_cv']})")
    print(f"Distância média-mediana: {est['distancia_media_mediana']:.2f}% "
          f"({est['classificacao_distancia']})")

    # ------------------------- QUARTIS E OUTLIERS ------------------------------
    print("\n" + "=" * 60)
    print("QUARTIS E OUTLIERS")
    print("=" * 60)
    print(f"Quartis: Q1 = R$ {est['q1']:.2f}, Q2 = R$ {est['q2']:.2f}, Q3 = R$ {est['q3']:.2f}")
    print(f"Intervalo interquartil (IQR): R$ {est['iqr']:.2f}")
    print(f"Limite inferior para outliers: R$ {est['limite_inferior']:.2f}")
    print(f"Limite superior para outliers: R$ {est['limite_superior']:.2f}")
    print(f"Outliers encontrados: {est['n_outliers']}")

    # ------------------------- FORMA DA DISTRIBUIÇÃO ---------------------------
    print("\n" + "=" * 60)
    print("FORMA DA DISTRIBUIÇÃO")
    print("=" * 60)
    forma = est["classificacao_forma_dist"]
    print(f"Assimetria: {est['assimetria']:.4f} ({forma['interpretacao_assimetria']})")
    print(f"Curtose (excesso): {est['curtose']:.4f} ({forma['interpretacao_curtose']})")

    # ------------------------- À VISTA x PARCELADO -----------------------------
    print("\n" + "=" * 60)
    print("À VISTA x PARCELADO")
    print("=" * 60)

    # Total geral usado como base para calcular os percentuais
    total_geral = est["total"]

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
        percentual = (total_cat / total_geral) * 100 if total_geral else 0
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

    # Seleciona os lançamentos fora dos limites calculados em calcular_estatisticas
    outliers = df[
        (df["valor"] < est["limite_inferior"]) | (df["valor"] > est["limite_superior"])
    ].copy()

    if outliers.empty:
        print("Nenhum outlier encontrado.")
    else:
        # Marca o tipo do outlier: "superior" por padrão, "inferior" se abaixo do limite
        outliers["tipo"] = "superior"
        outliers.loc[outliers["valor"] < est["limite_inferior"], "tipo"] = "inferior"

        # Agrupa os outliers por estabelecimento (quantidade e total) e ordena pelo total
        agrupado = (
            outliers.groupby("estabelecimento")["valor"]
            .agg(quantidade="count", total="sum")
            .sort_values("total", ascending=False)
        )

        # iterrows() percorre linha a linha: o índice é o estabelecimento
        for estabelecimento, linha in agrupado.iterrows():
            print(f"{estabelecimento:<30} | {int(linha['quantidade']):>3} lanç. | "
                  f"R$ {linha['total']:.2f}")

    # ------------------------- ASSINATURAS -------------------------------------
    print("\n" + "=" * 60)
    print("ASSINATURAS")
    print("=" * 60)

    # Filtra a categoria de assinaturas (comparação sem diferenciar maiúsculas),
    # mantém só estabelecimento e valor, soma por estabelecimento e ordena
    assinaturas = df.loc[
        df["categoria"].str.casefold() == CATEGORIA_ASSINATURAS.casefold(),
        ["estabelecimento", "valor"],
    ]
    if assinaturas.empty:
        print(f"Nenhum lançamento na categoria '{CATEGORIA_ASSINATURAS}'.")
    else:
        print(
            assinaturas
            .groupby("estabelecimento")["valor"]
            .sum()
            .sort_values(ascending=False)
        )

    # ------------------------- ENCARGOS ----------------------------------------
    print("\n" + "=" * 60)
    print("ENCARGOS")
    print("=" * 60)

    # Seleciona categorias que contenham "juros" (juros, multas e IOF).
    # case=False ignora maiúsculas/minúsculas; na=False trata vazios como não-casamento;
    # regex=False trata o texto como literal (não como expressão regular).
    enc = df[df["categoria"].str.contains("juros", case=False, na=False, regex=False)]
    print(f"Total em encargos: R$ {enc['valor'].sum():.2f} ({len(enc)} lançamentos)")

    # ------------------------- COMPROMISSOS FUTUROS ----------------------------
    print("\n" + "=" * 60)
    print("COMPROMISSOS FUTUROS (estimativa)")
    print("=" * 60)

    comp = calcular_compromissos(df)

    print(f"Compras parceladas em aberto: {len(comp)}")
    if comp.empty:
        print("Nenhuma parcela a pagar.")
    else:
        # to_string() evita que o pandas corte colunas com "..." em tabelas largas
        print(comp.round(2).to_string())
    print(f"Total estimado a pagar: R$ {comp['valor_restante'].sum():.2f}")


# =============================================================================
# EXECUÇÃO
# =============================================================================

def limpar_tela() -> None:
    """Limpa o terminal apenas quando ele é interativo (evita erro no Windows)."""
    if not sys.stdout.isatty():
        return
    os.system("cls" if os.name == "nt" else "clear")


def criar_parser() -> argparse.ArgumentParser:
    """Monta os argumentos de linha de comando do script."""
    parser = argparse.ArgumentParser(
        description="Análise financeira de faturas de cartão de crédito."
    )
    parser.add_argument(
        "csv",
        nargs="?",
        type=Path,
        default=ARQUIVO_PADRAO,
        help="Caminho do CSV de lançamentos (padrão: %(default)s)",
    )
    parser.add_argument(
        "--sem-limpar",
        action="store_true",
        help="Não limpa a tela do terminal antes de executar",
    )
    return parser


def main() -> None:
    """Ponto de entrada: carrega, prepara e imprime o relatório."""
    args = criar_parser().parse_args()

    if not args.sem_limpar:
        limpar_tela()

    try:
        df = preparar_dados(carregar_dados(args.csv))
        imprimir_relatorio(df)
    except Exception as e:
        # Mostra a mensagem de erro de forma amigável e encerra com código 1
        print(f"Erro ({type(e).__name__}): {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
