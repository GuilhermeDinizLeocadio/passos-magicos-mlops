"""Ingestão, harmonização e quality checks da base PEDE (Passos Mágicos).

Funções em pandas puro (sem Spark) para poderem ser testadas com pytest fora da Databricks.
O notebook `01_data_quality_and_features` cuida da leitura/escrita em Delta.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime

import numpy as np
import pandas as pd

ANOS = [2022, 2023, 2024, 2025]
INDICADORES = ["iaa", "ieg", "ips", "ipp", "ida", "ipv", "ian"]
NOTAS = ["mat", "por", "ing"]
TOLERANCIA_ESCALA = 0.05  # valores até 10,05 são arredondamento da planilha → ajustados para 10

# Colunas de identificação pessoal: ficam só na bronze (acesso restrito) e nunca passam para a silver.
PII = ["nome", "nome_anonimizado", "avaliador1", "avaliador2", "avaliador3", "avaliador4",
       "avaliador5", "avaliador6", "escola", "data_de_nasc", "ano_nasc"]

# Colunas que existem na planilha mas não entram na silver (e por quê).
DESCARTADAS = {
    "turma": "código de turma não é necessário; a fase já é extraída da coluna Fase",
    "cg|cf|ct": "classificações (rankings) derivadas do INDE do próprio ano",
    "rec_av*|rec_psicologia": "preenchidas só em 2022 e influenciam a fase do ano seguinte (risco de leakage)",
    "indicado|atingiu_pv": "preenchidas só em 2022 (ver docs/problem_definition.md §7)",
    "destaque_*": "texto livre derivado dos próprios indicadores; preenchido só em 2022",
    "ativo_inativo*": "100% 'Cursando' — sem informação",
    "pedra_20..pedra_24 / inde_22..inde_24": "histórico já representado pelas linhas dos anos anteriores "
                                             "(exceto a Pedra do ano anterior, mantida como feature)",
}

# Mapeamento: nome sanitizado na bronze → nome padronizado na silver, por ano.
MAPA_COLUNAS = {
    2022: {"idade_22": "idade", "inde_22": "inde", "pedra_22": "pedra", "pedra_21": "pedra_ano_anterior",
           "matem": "mat", "portug": "por", "ingles": "ing", "defas": "defasagem", "no_av": "n_avaliacoes"},
    2023: {"inde_2023": "inde", "pedra_2023": "pedra", "pedra_22": "pedra_ano_anterior", "no_av": "n_avaliacoes"},
    2024: {"inde_2024": "inde", "pedra_2024": "pedra", "pedra_23": "pedra_ano_anterior", "no_av": "n_avaliacoes"},
    2025: {"inde_2025": "inde", "pedra_2025": "pedra", "pedra_24": "pedra_ano_anterior", "no_av": "n_avaliacoes"},
}

SCHEMA_SILVER = [
    "ano", "ra_hash", "fase_original", "fase_num", "fase_ideal_num", "idade", "genero", "ano_ingresso",
    "anos_na_associacao", "instituicao_cat", "pedra", "pedra_ano_anterior", "inde",
    *INDICADORES, *NOTAS, "n_avaliacoes", "defasagem",
]


# ---------------------------------------------------------------- bronze
def sanitizar_nome(nome: str) -> str:
    """'Nº Av' → 'no_av'; 'Ativo/ Inativo' → 'ativo_inativo' (Delta não aceita espaços e acentos)."""
    s = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode()
    return re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()


def preparar_bronze(df: pd.DataFrame) -> pd.DataFrame:
    """Bronze = dado como veio: só renomeia colunas para nomes válidos e guarda tudo como texto."""
    out = df.copy()
    out.columns = [sanitizar_nome(c) for c in out.columns]
    return out.astype(object).where(out.notna(), None).map(lambda v: None if v is None else str(v))


# ---------------------------------------------------------------- conversões
def para_numero(s: pd.Series) -> pd.Series:
    """Texto → número: vírgula decimal, vazios e marcadores como 'INCLUIR' viram nulo."""
    t = s.astype("string").str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(t.where(t != ""), errors="coerce").astype(float)


def para_idade(s: pd.Series) -> pd.Series:
    """Corrige idades gravadas pelo Excel como data (ex.: '1900-01-08' = 8 anos)."""
    def conv(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return np.nan
        txt = str(v).strip()
        if txt.startswith("1900-"):
            return float((datetime.fromisoformat(txt[:10]) - datetime(1899, 12, 31)).days)
        try:
            return float(txt.replace(",", "."))
        except ValueError:
            return np.nan
    return s.map(conv).astype(float)


def fase_para_numero(v) -> float:
    """'ALFA' → 0; 'FASE 3' → 3; '7E' → 7; 'Fase 2 (5º e 6º ano)' → 2."""
    if v is None:
        return np.nan
    s = str(v).strip().upper()
    if s.startswith("ALFA"):
        return 0.0
    m = re.search(r"\d+", s)
    return float(m.group()) if m else np.nan


def padronizar_genero(v):
    s = str(v).strip().lower() if v is not None else ""
    if s in {"menina", "feminino"}:
        return "F"
    if s in {"menino", "masculino"}:
        return "M"
    return None


def padronizar_instituicao(v):
    s = sanitizar_nome(v) if v is not None else ""
    if not s:
        return None
    if "publica" in s:
        return "publica"
    if "privada" in s or "rede_decisao" in s or "escola_jp_ii" in s:
        return "privada"
    if "concluiu" in s or "universit" in s or "formado" in s:
        return "concluiu_em_ou_superior"
    return "outros"


def padronizar_pedra(v):
    s = sanitizar_nome(v) if v is not None else ""
    return {"quartzo": "Quartzo", "agata": "Ágata", "ametista": "Ametista", "topazio": "Topázio"}.get(s)


def chave_ra(ra: pd.Series, ano: int) -> pd.Series:
    """RA de 2025 foi renumerado: ganha um prefixo para nunca colidir com o RA de 2022–2024."""
    return ra if ano < 2025 else ra.map(lambda r: None if r is None else f"pede2025:{r}")


def hash_ra(ra: pd.Series, salt: str) -> pd.Series:
    """RA → SHA-256 com salt (o salt fica no Databricks Secrets, nunca no código)."""
    return ra.map(lambda r: None if r is None else hashlib.sha256(f"{salt}|{r}".encode()).hexdigest())


# ---------------------------------------------------------------- silver
def harmonizar_ano(bronze: pd.DataFrame, ano: int, salt: str) -> tuple[pd.DataFrame, list[dict]]:
    """Bronze de um ano → schema único da silver. Devolve (dataframe, log de transformações)."""
    log = []
    def registrar(transformacao, motivo, linhas):
        log.append({"ano": ano, "transformacao": transformacao, "motivo": motivo, "linhas_afetadas": int(linhas)})

    df = bronze.rename(columns=MAPA_COLUNAS[ano]).copy()
    out = pd.DataFrame(index=df.index)
    out["ano"] = ano
    out["ra_hash"] = hash_ra(chave_ra(df["ra"], ano), salt)
    registrar("RA → ra_hash (SHA-256 + salt)", "pseudonimização da chave do aluno"
              + ("; RA renumerado em 2025 recebe prefixo para não colidir" if ano == 2025 else ""), len(df))

    out["fase_original"] = df["fase"]
    out["fase_num"] = df["fase"].map(fase_para_numero)
    out["fase_ideal_num"] = df["fase_ideal"].map(fase_para_numero)
    registrar("Fase/Fase ideal texto → número", "formatos diferentes por ano (3, 'FASE 3', '3B', 'ALFA')", len(df))

    idade_bruta = df["idade"]
    out["idade"] = para_idade(idade_bruta)
    registrar("idade gravada como data → número", "Excel converteu idades em datas (1900-01-08 = 8 anos)",
              idade_bruta.astype("string").str.startswith("1900-").sum())

    out["genero"] = df["genero"].map(padronizar_genero)
    out["ano_ingresso"] = para_numero(df["ano_ingresso"])
    out["anos_na_associacao"] = ano - out["ano_ingresso"]
    out["instituicao_cat"] = df["instituicao_de_ensino"].map(padronizar_instituicao)
    registrar("gênero e instituição → categorias padronizadas", "rótulos diferentes por ano (Menina/Feminino…)", len(df))

    for col in ["pedra", "pedra_ano_anterior"]:
        bruto = df[col] if col in df else pd.Series(None, index=df.index, dtype=object)
        out[col] = bruto.map(padronizar_pedra)
        n_incluir = (bruto.astype("string").str.upper() == "INCLUIR").sum()
        if n_incluir:
            registrar(f"{col} 'INCLUIR' → nulo", "marcador administrativo, não é uma pedra", n_incluir)

    out["inde"] = para_numero(df["inde"])
    for col in INDICADORES + NOTAS + ["n_avaliacoes", "defasagem"]:
        out[col] = para_numero(df[col]) if col in df else np.nan
    if "ipp" not in df:
        registrar("ipp ausente → nulo", "IPP não existe em 2022", len(df))

    for col in ["inde", *INDICADORES, *NOTAS]:
        acima = out[col].between(10, 10 + TOLERANCIA_ESCALA, inclusive="right")
        if acima.any():
            out.loc[acima, col] = 10.0
            registrar(f"{col} entre 10 e 10,05 → 10", "arredondamento da planilha acima da escala 0–10", acima.sum())

    out = out[SCHEMA_SILVER]
    texto = ["ra_hash", "fase_original", "genero", "instituicao_cat", "pedra", "pedra_ano_anterior"]
    out[texto] = out[texto].astype(object).where(out[texto].notna(), None)   # nulos de texto = None
    return out, log


# ---------------------------------------------------------------- vínculo 2024 → 2025
def vincular_2024_2025(bronze24: pd.DataFrame, bronze25: pd.DataFrame) -> pd.DataFrame:
    """RA foi renumerado em 2025. Vincula por INDE 24 + gênero + data de nascimento (só em memória).

    Retorna apenas pares 1:1 com as colunas ra_2024 e ra_2025.
    """
    def chave(df, col_inde):
        return pd.DataFrame({
            "ra": df["ra"],
            "k_inde": para_numero(df[col_inde]).round(3),
            "k_genero": df["genero"].map(padronizar_genero),
            "k_nasc": pd.to_datetime(df["data_de_nasc"], errors="coerce").dt.date,
        }).dropna()
    k = ["k_inde", "k_genero", "k_nasc"]
    v = chave(bronze24, "inde_2024").merge(chave(bronze25, "inde_24"), on=k, suffixes=("_2024", "_2025"))
    v = v[~v["ra_2024"].duplicated(keep=False) & ~v["ra_2025"].duplicated(keep=False)]
    return v[["ra_2024", "ra_2025"]].reset_index(drop=True)


# ---------------------------------------------------------------- gold
def p25_inde(silver: pd.DataFrame, ano: int) -> float:
    d = silver[(silver["ano"] == ano) & silver["fase_num"].between(0, 7)]
    return float(d["inde"].quantile(0.25))


def construir_gold(silver: pd.DataFrame, pares: dict[tuple[int, int], str]) -> pd.DataFrame:
    """Pares t→t+1: features do ano t + alvo do ano t+1 (ver docs/problem_definition.md).

    `pares` = {(2022, 2023): "treino", (2023, 2024): "teste"}.
    Nenhuma coluna do ano t+1 além do alvo entra na gold (evita leakage).
    """
    blocos = []
    for (t, t1), uso in pares.items():
        a = silver[silver["ano"] == t]
        b = silver[silver["ano"] == t1][["ra_hash", "fase_num", "inde"]].rename(
            columns={"fase_num": "fase_num_t1", "inde": "inde_t1"})
        p = a.merge(b, on="ra_hash", how="inner")
        p = p[p["fase_num"].between(0, 7) & p["fase_num_t1"].between(0, 7)
              & p["inde"].notna() & p["inde_t1"].notna()].copy()
        corte = p25_inde(silver, t1)
        p["alvo"] = (p["inde_t1"] < corte).astype(int)
        p["ano_referencia"], p["ano_alvo"], p["uso"], p["corte_p25_alvo"] = t, t1, uso, round(corte, 4)
        blocos.append(p.drop(columns=["fase_num_t1", "inde_t1"]))
    gold = pd.concat(blocos, ignore_index=True)
    return gold.drop(columns=["ano"])


# ---------------------------------------------------------------- quality checks
def _resultado(check, severidade, passou, ano=None, coluna=None, valor=None, limite=None, detalhe=""):
    return {"check": check, "severidade": severidade, "passou": bool(passou), "ano": ano, "coluna": coluna,
            "valor": None if valor is None else float(valor), "limite": limite, "detalhe": detalhe}


def checar_silver(silver: pd.DataFrame) -> pd.DataFrame:
    """Checks da silver. Severidade 'critico' interrompe o pipeline; 'alerta' só registra."""
    r = []
    faltando = [c for c in SCHEMA_SILVER if c not in silver.columns]
    r.append(_resultado("schema", "critico", not faltando, detalhe=f"faltando: {faltando}" if faltando else "ok"))
    sobrando = [c for c in silver.columns if c in PII]
    r.append(_resultado("pii_ausente", "critico", not sobrando, detalhe=f"PII encontrada: {sobrando}" if sobrando else "ok"))

    dup = silver.duplicated(["ra_hash", "ano"]).sum()
    r.append(_resultado("duplicatas (ra_hash, ano)", "critico", dup == 0, valor=dup, limite="0"))

    for ano, d in silver.groupby("ano"):
        for col in ["ra_hash", "fase_num", "idade"]:
            n = d[col].isna().sum()
            r.append(_resultado("nulos em chave", "critico", n == 0, ano, col, n, "0"))
        for col in ["inde", *INDICADORES, *NOTAS, "defasagem", "pedra", "genero", "instituicao_cat"]:
            pct = d[col].isna().mean() * 100
            r.append(_resultado("% nulos", "alerta", pct <= 50, ano, col, round(pct, 2), "≤ 50%"))
        for col in ["inde", *INDICADORES, *NOTAS]:
            fora = (~d[col].dropna().between(0, 10)).sum()
            r.append(_resultado("faixa 0–10", "critico", fora == 0, ano, col, fora, "0 fora da faixa"))
        fora = (~d["idade"].dropna().between(5, 30)).sum()
        r.append(_resultado("faixa idade 5–30", "critico", fora == 0, ano, "idade", fora, "0"))
        fora = (~d["defasagem"].dropna().between(-8, 5)).sum()
        r.append(_resultado("faixa defasagem −8 a 5", "critico", fora == 0, ano, "defasagem", fora, "0"))

        media = d[NOTAS].mean(axis=1)
        ok = d["ida"].notna() & media.notna()
        pct = ((d.loc[ok, "ida"] - media[ok]).abs() > 0.5).mean() * 100 if ok.any() else 0.0
        r.append(_resultado("consistência IDA ≈ média(Mat, Por, Ing)", "alerta", pct <= 5, ano, "ida",
                            round(pct, 2), "≤ 5% divergentes"))

        ordem = ["Quartzo", "Ágata", "Ametista", "Topázio"]
        med = d.groupby("pedra")["inde"].median().reindex(ordem).dropna()
        r.append(_resultado("Pedra coerente com INDE (medianas crescentes)", "alerta",
                            med.is_monotonic_increasing, ano, "pedra",
                            detalhe=", ".join(f"{k}={v:.2f}" for k, v in med.items())))
    return pd.DataFrame(r)


def checar_gold(gold: pd.DataFrame) -> pd.DataFrame:
    r = []
    sobrando = [c for c in gold.columns if c in PII or c in {"inde_t1", "fase_num_t1"}]
    r.append(_resultado("gold sem PII e sem dados de t+1", "critico", not sobrando, detalhe=str(sobrando or "ok")))
    for uso, d in gold.groupby("uso"):
        prev = d["alvo"].mean() * 100
        r.append(_resultado("distribuição do alvo", "critico", 10 <= prev <= 50, d["ano_alvo"].iloc[0], "alvo",
                            round(prev, 2), "10% a 50%", f"{uso}: {int(d['alvo'].sum())} positivos de {len(d)}"))
        dup = d.duplicated(["ra_hash"]).sum()
        r.append(_resultado("um par por aluno", "critico", dup == 0, d["ano_alvo"].iloc[0], "ra_hash", dup, "0", uso))
    return pd.DataFrame(r)


def falhas_criticas(resultados: pd.DataFrame) -> pd.DataFrame:
    return resultados[(resultados["severidade"] == "critico") & ~resultados["passou"]]