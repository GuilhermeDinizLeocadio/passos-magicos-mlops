# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 00b · Análise de alvos candidatos (Etapa 1)
# MAGIC Reconfirma com código os fatos da base e mede, para cada alvo candidato, **n**, **prevalência** e **disponibilidade por ano**.
# MAGIC Notebook exploratório: não grava tabelas. A decisão do alvo vai para `docs/problem_definition.md`.

# COMMAND ----------

# MAGIC %pip install openpyxl -q

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import re
import numpy as np
import pandas as pd

CATALOG, SCHEMA = "workspace", "passos_magicos"
XLSX = f"/Volumes/{CATALOG}/{SCHEMA}/raw/BASE DE DADOS PEDE - DATATHON.xlsx"

def mostrar(df):
    """display() converte pandas em Spark: nomes de coluna e valores mistos precisam virar texto."""
    display(df.reset_index(drop=True).rename(columns=str).astype(str))

abas = pd.read_excel(XLSX, sheet_name=None)
for nome, df in abas.items():
    print(f"{nome}: {df.shape[0]} linhas × {df.shape[1]} colunas")

# COMMAND ----------

# MAGIC %md ## 1. Harmonização mínima (só o necessário para esta análise)

# COMMAND ----------

def fase_num(v):
    """ALFA → 0; 'FASE 3' → 3; '7E' → 7; '11A' → 11; 3 → 3."""
    s = str(v).strip().upper()
    if s.startswith("ALFA"):
        return 0
    m = re.search(r"\d+", s)
    return int(m.group()) if m else np.nan

RENOMEAR = {
    2022: {"Defas": "defasagem", "INDE 22": "inde", "Pedra 22": "pedra"},
    2023: {"Defasagem": "defasagem", "INDE 2023": "inde", "Pedra 2023": "pedra"},
    2024: {"Defasagem": "defasagem", "INDE 2024": "inde", "Pedra 2024": "pedra"},
    2025: {"Defasagem": "defasagem", "INDE 2025": "inde", "Pedra 2025": "pedra"},
}

anos = {}
for ano in [2022, 2023, 2024, 2025]:
    df = abas[f"PEDE{ano}"].rename(columns=RENOMEAR[ano]).copy()
    df["ano"] = ano
    df["fase_num"] = df["Fase"].map(fase_num)
    df["inde"] = pd.to_numeric(df["inde"], errors="coerce")   # 'INCLUIR' e vazios → nulo
    df["defasagem"] = pd.to_numeric(df["defasagem"], errors="coerce")
    anos[ano] = df
    print(ano, "fases:", sorted(df["fase_num"].dropna().unique().astype(int).tolist()),
          "| INDE nulo:", df["inde"].isna().sum())

# COMMAND ----------

# MAGIC %md ## 2. Reconfirmação dos fatos da base

# COMMAND ----------

fatos = []
for ano, df in anos.items():
    pv = df["Atingiu PV"].value_counts(dropna=False).to_dict()
    ind = df["Indicado"].value_counts(dropna=False).to_dict()
    ativo = df["Ativo/ Inativo"].value_counts(dropna=False).to_dict() if "Ativo/ Inativo" in df else "coluna ausente"
    fatos.append({"ano": ano, "linhas": len(df), "RA duplicado": df["RA"].duplicated().sum(),
                  "Atingiu PV": pv, "Indicado": ind, "Ativo/Inativo": ativo,
                  "defasagem <= -2": int((df["defasagem"] <= -2).sum())})
mostrar(pd.DataFrame(fatos))

# COMMAND ----------

def sobreposicao(a, b):
    return len(set(anos[a]["RA"]) & set(anos[b]["RA"]))

# INDE 22 da aba 2023 deve bater com o INDE 22 da aba 2022 para o mesmo RA
m = anos[2022][["RA", "inde"]].merge(abas["PEDE2023"][["RA", "INDE 22"]], on="RA")
match_22_23 = (m["inde"].round(3) == pd.to_numeric(m["INDE 22"], errors="coerce").round(3)).mean()

# INDE 24 da aba 2025 deveria bater com o INDE 2024 da aba 2024 se o RA fosse o mesmo aluno
m = anos[2024][["RA", "inde"]].merge(abas["PEDE2025"][["RA", "INDE 24"]], on="RA")
match_24_25_ra = (m["inde"].round(3) == pd.to_numeric(m["INDE 24"], errors="coerce").round(3)).mean()

mostrar(pd.DataFrame([
    {"vínculo": "RA 2022 ∩ 2023", "alunos": sobreposicao(2022, 2023), "INDE confere": f"{match_22_23:.1%}"},
    {"vínculo": "RA 2023 ∩ 2024", "alunos": sobreposicao(2023, 2024), "INDE confere": "—"},
    {"vínculo": "RA 2024 ∩ 2025", "alunos": sobreposicao(2024, 2025), "INDE confere": f"{match_24_25_ra:.1%}  ← RA renumerado"},
]))

# COMMAND ----------

# MAGIC %md ### Vínculo alternativo 2024 → 2025 (INDE 24 + gênero + data de nascimento)
# MAGIC Data de nascimento é usada **só aqui, como chave de vínculo**, e não vai para nenhuma tabela.

# COMMAND ----------

def chave(df, col_inde):
    return df.assign(
        k_inde=pd.to_numeric(df[col_inde], errors="coerce").round(3),
        k_nasc=pd.to_datetime(df["Data de Nasc"], errors="coerce").dt.date,
    ).dropna(subset=["k_inde", "k_nasc"])

K = ["k_inde", "Gênero", "k_nasc"]
c24 = chave(abas["PEDE2024"], "INDE 2024")
c25 = chave(abas["PEDE2025"], "INDE 24")
vinc = c24[K + ["RA"]].merge(c25[K + ["RA"]], on=K, suffixes=("_24", "_25"))

print(f"2024 com INDE: {len(c24)} | 2025 com INDE 24 preenchido: {len(c25)}")
print(f"chaves duplicadas → 2024: {c24.duplicated(K).sum()} | 2025: {c25.duplicated(K).sum()}")
print(f"pares encontrados: {len(vinc)} | RA_24 únicos: {vinc.RA_24.nunique()} | RA_25 únicos: {vinc.RA_25.nunique()}")
print(f"taxa de match sobre 2025 com INDE 24: {len(vinc) / len(c25):.1%}")

# mantém só vínculos 1:1
vinc = vinc[~vinc.RA_24.duplicated(keep=False) & ~vinc.RA_25.duplicated(keep=False)]
mapa_24_25 = dict(zip(vinc.RA_24, vinc.RA_25))
print(f"vínculos 1:1 mantidos: {len(mapa_24_25)}")

# COMMAND ----------

# MAGIC %md ## 3. Pares longitudinais (ano t → ano t+1)
# MAGIC População: alunos nas **fases 0 a 7 da estrutura antiga** no ano t (exclui universitários e formados, cujo INDE e defasagem seguem outra lógica).

# COMMAND ----------

COLS = ["RA", "ano", "fase_num", "defasagem", "inde"]

def pares(t, mapa=None):
    a = anos[t][COLS].copy()
    b = anos[t + 1][COLS].copy()
    if mapa is not None:
        a["RA"] = a["RA"].map(mapa)          # traduz RA_2024 → RA_2025
        a = a.dropna(subset=["RA"])
    p = a.merge(b, on="RA", suffixes=("_t", "_t1"))
    return p[p["fase_num_t"].between(0, 7)]

P = {
    "2022→2023": pares(2022),
    "2023→2024": pares(2023),
    "2024→2025 (vínculo alternativo)": pares(2024, mapa_24_25),
}
for k, p in P.items():
    print(f"{k}: {len(p)} pares")

# COMMAND ----------

# MAGIC %md ## 4. Alvos candidatos: n, prevalência e baseline de regra

# COMMAND ----------

linhas = []
for k, p in P.items():
    yA = p["defasagem_t1"] <= -2                      # A: defasagem severa no ano seguinte
    yA2 = p["defasagem_t1"] < p["defasagem_t"]          # A': piora da defasagem
    p25 = anos[int(k[5:9])]["inde"].quantile(0.25)      # B: INDE t+1 abaixo do p25 do próprio ano
    yB = p["inde_t1"] < p25
    regra = p["defasagem_t"] <= -2                    # baseline de regra para A
    tp = (yA & regra).sum()
    linhas.append({
        "par": k, "n": len(p),
        "A: def_t+1 ≤ −2 (positivos)": int(yA.sum()), "A prevalência": round(yA.mean(), 3),
        "A': piora (prev.)": round(yA2.mean(), 3),
        "B: INDE_t+1 < p25 (positivos)": int(yB.sum()), "B prevalência": round(yB.mean(), 3),
        "B: INDE_t+1 nulo": int(p["inde_t1"].isna().sum()),
        "regra def_t ≤ −2 → recall A": round(tp / max(yA.sum(), 1), 3),
        "regra → precisão A": round(tp / max(regra.sum(), 1), 3),
        "novos severos (não-severo em t)": int((yA & ~regra).sum()),
    })
tabela_alvos = pd.DataFrame(linhas)
mostrar(tabela_alvos)

# COMMAND ----------

# MAGIC %md ### Transição da defasagem (t → t+1)

# COMMAND ----------

for k, p in P.items():
    print(k)
    mostrar(pd.crosstab(p["defasagem_t"], p["defasagem_t1"]).reset_index())

# COMMAND ----------

# MAGIC %md ## 5. Candidato C: Ponto de Virada

# COMMAND ----------

pv = pd.DataFrame({ano: df["Atingiu PV"].notna().sum() for ano, df in anos.items()}, index=["linhas com 'Atingiu PV' preenchido"])
mostrar(pv.reset_index())
print("Só 2022 tem o rótulo → não há par t→t+1 nem validação temporal possível para PV.")

# COMMAND ----------

## 6. Alvo escolhido (B): população final, corte p25 e baseline de regra



# COMMAND ----------

def p25_ano(ano):
    """Corte do alvo: percentil 25 do INDE entre alunos das fases 0–7 daquele ano."""
    d = anos[ano]
    return d.loc[d["fase_num"].between(0, 7), "inde"].quantile(0.25)

final = []
for k in ["2022→2023", "2023→2024"]:
    t, t1 = int(k[:4]), int(k[5:9])
    p = P[k]
    q = p[p["fase_num_t1"].between(0, 7) & p["inde_t"].notna() & p["inde_t1"].notna()]
    y = q["inde_t1"] < p25_ano(t1)          # alvo B
    regra = q["inde_t"] < p25_ano(t)        # baseline: "INDE atual abaixo do p25 do ano atual"
    tp = (y & regra).sum()
    final.append({
        "par": k, "uso": "treino" if t == 2022 else "teste (usado 1 vez)",
        "pares antes do filtro": len(p), "população final": len(q),
        "corte p25 (ano t+1)": round(p25_ano(t1), 3),
        "positivos": int(y.sum()), "prevalência": round(y.mean(), 3),
        "regra: sinalizados": int(regra.sum()),
        "regra: recall": round(tp / y.sum(), 3), "regra: precisão": round(tp / regra.sum(), 3),
    })
mostrar(pd.DataFrame(final))
