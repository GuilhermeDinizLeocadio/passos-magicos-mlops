# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Qualidade e preparação dos dados (Etapa 2)
# MAGIC
# MAGIC Pipeline em camadas (medalhão):
# MAGIC
# MAGIC | Camada | Tabela(s) | O que é |
# MAGIC |---|---|---|
# MAGIC | **Bronze** | `bronze_pede_2022` … `bronze_pede_2025` | Cada aba do Excel como veio (tudo texto) + metadados de ingestão |
# MAGIC | **Silver** | `silver_alunos`, `silver_transform_log`, `silver_vinculo_2024_2025` | Schema único, tipos corrigidos, **sem PII**, RA pseudonimizado |
# MAGIC | **Gold** | `gold_treino_teste` | Pares t→t+1: features do ano t + alvo do ano t+1 |
# MAGIC | **Qualidade** | `dq_results` | Resultado de cada check, por execução |
# MAGIC
# MAGIC A lógica fica em `src/data.py` (testável com pytest); este notebook só lê e grava as tabelas Delta.
# MAGIC Checks **críticos** que falham interrompem o pipeline.

# COMMAND ----------

# MAGIC %pip install openpyxl -q

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md ## 0. Configuração

# COMMAND ----------

import os, sys, uuid, secrets, importlib
from datetime import datetime, timezone

import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql import types as T

sys.path.insert(0, os.path.abspath(".."))      # raiz do repositório → permite `import src`
import src.data as D
importlib.reload(D)                             # pega alterações do src/ sem reiniciar

CATALOG, SCHEMA = "workspace", "passos_magicos"
XLSX = f"/Volumes/{CATALOG}/{SCHEMA}/raw/BASE DE DADOS PEDE - DATATHON.xlsx"
def tabela(nome): return f"{CATALOG}.{SCHEMA}.{nome}"

RUN_ID = uuid.uuid4().hex[:12]
AGORA = datetime.now(timezone.utc)
print(f"run_id = {RUN_ID}")

# Salt do hash do RA: gerado uma vez e guardado no Databricks Secrets (nunca aparece no código nem no Git)
SCOPE, KEY = "passos_magicos", "ra_salt"
try:
    SALT = dbutils.secrets.get(SCOPE, KEY)
    print("salt lido do Secrets ✅")
except Exception:
    from databricks.sdk import WorkspaceClient
    WorkspaceClient().secrets.put_secret(scope=SCOPE, key=KEY, string_value=secrets.token_hex(32))
    SALT = dbutils.secrets.get(SCOPE, KEY)
    print("salt criado e guardado no Secrets ✅")

def para_spark(pdf, schema=None):
    """pandas → Spark trocando NaN por nulo (Spark trata NaN e nulo de forma diferente)."""
    pdf = pdf.copy()
    for c in pdf.columns:
        if pdf[c].dtype == object:
            pdf[c] = pdf[c].where(pdf[c].notna(), None)
    sdf = spark.createDataFrame(pdf, schema=schema)
    for c, tipo in sdf.dtypes:
        if tipo in ("double", "float"):
            sdf = sdf.withColumn(c, F.when(F.isnan(c), None).otherwise(F.col(c)))
    return sdf

def gravar(sdf, nome, modo="overwrite"):
    (sdf.write.mode(modo).option("overwriteSchema", "true" if modo == "overwrite" else "false")
        .saveAsTable(tabela(nome)))
    print(f"  → {tabela(nome)}: {spark.table(tabela(nome)).count()} linhas")

# COMMAND ----------

# MAGIC %md ## 1. Bronze: cada aba como veio
# MAGIC Só duas mudanças: nomes de coluna válidos para Delta (sem espaço e acento) e tudo como texto (evita perder valores como "INCLUIR").

# COMMAND ----------

abas = pd.read_excel(XLSX, sheet_name=None)

for ano in D.ANOS:
    b = D.preparar_bronze(abas[f"PEDE{ano}"])
    schema = T.StructType([T.StructField(c, T.StringType()) for c in b.columns])
    sdf = (para_spark(b, schema)
           .withColumn("_source_file", F.lit(os.path.basename(XLSX)))
           .withColumn("_sheet", F.lit(f"PEDE{ano}"))
           .withColumn("_ingested_at", F.lit(AGORA)))
    gravar(sdf, f"bronze_pede_{ano}")

# COMMAND ----------

# MAGIC %md ## 2. Silver: schema único, tipos corrigidos, sem PII

# COMMAND ----------

def ler_bronze(ano):
    return spark.table(tabela(f"bronze_pede_{ano}")).drop("_source_file", "_sheet", "_ingested_at").toPandas()

bronze = {ano: ler_bronze(ano) for ano in D.ANOS}

partes, log = [], []
for ano in D.ANOS:
    s, l = D.harmonizar_ano(bronze[ano], ano, SALT)
    partes.append(s)
    log += l
silver = pd.concat(partes, ignore_index=True)

gravar(para_spark(silver), "silver_alunos")

log_df = pd.DataFrame(log).assign(run_id=RUN_ID)
gravar(para_spark(log_df), "silver_transform_log")
display(log_df)

# COMMAND ----------

# MAGIC %md ### Vínculo 2024 → 2025 (RA renumerado)
# MAGIC Data de nascimento usada só em memória como chave; a tabela guarda apenas os dois hashes.

# COMMAND ----------

v = D.vincular_2024_2025(bronze[2024], bronze[2025])
vinculo = pd.DataFrame({
    "ra_hash_2024": D.hash_ra(D.chave_ra(v["ra_2024"], 2024), SALT),
    "ra_hash_2025": D.hash_ra(D.chave_ra(v["ra_2025"], 2025), SALT),
})
gravar(para_spark(vinculo), "silver_vinculo_2024_2025")
del bronze, v   # descarta da memória os dataframes com PII

# COMMAND ----------

# MAGIC %md ## 3. Quality checks da silver
# MAGIC `critico` → interrompe o pipeline · `alerta` → registra e segue (documentado)

# COMMAND ----------

DQ_SCHEMA = T.StructType([
    T.StructField("check", T.StringType()), T.StructField("severidade", T.StringType()),
    T.StructField("passou", T.BooleanType()), T.StructField("ano", T.DoubleType()),
    T.StructField("coluna", T.StringType()), T.StructField("valor", T.DoubleType()),
    T.StructField("limite", T.StringType()), T.StructField("detalhe", T.StringType()),
])

def registrar_dq(resultados, camada):
    sdf = (para_spark(resultados[[f.name for f in DQ_SCHEMA.fields]], DQ_SCHEMA)
           .withColumn("camada", F.lit(camada))
           .withColumn("run_id", F.lit(RUN_ID))
           .withColumn("executado_em", F.lit(AGORA)))
    gravar(sdf, "dq_results", modo="append")
    falhas = D.falhas_criticas(resultados)
    if len(falhas):
        display(falhas)
        raise RuntimeError(f"{len(falhas)} check(s) crítico(s) falharam na camada {camada} — pipeline interrompido.")
    print(f"✅ {camada}: {len(resultados)} checks, 0 falhas críticas, "
          f"{(~resultados['passou']).sum()} alerta(s)")

dq_silver = D.checar_silver(silver)
registrar_dq(dq_silver, "silver")
display(dq_silver[~dq_silver["passou"] | dq_silver["check"].str.startswith("Pedra")])

# COMMAND ----------

# MAGIC %md ## 4. Gold: pares t→t+1 (features de t + alvo de t+1)

# COMMAND ----------

gold = D.construir_gold(silver, {(2022, 2023): "treino", (2023, 2024): "teste"})
dq_gold = D.checar_gold(gold)
registrar_dq(dq_gold, "gold")
gravar(para_spark(gold), "gold_treino_teste")

display(gold.groupby("uso").agg(pares=("alvo", "size"), positivos=("alvo", "sum"),
                                prevalencia=("alvo", "mean"), corte_p25=("corte_p25_alvo", "first")).reset_index())

# COMMAND ----------

# MAGIC %md ## 5. Resumo e versões das tabelas
# MAGIC A versão Delta da gold (`data_version`) vai como tag em cada run do MLflow (Etapa 5): assim sabemos com que dados cada modelo foi treinado.

# COMMAND ----------

resumo = []
for nome in [*[f"bronze_pede_{a}" for a in D.ANOS], "silver_alunos", "silver_transform_log",
             "silver_vinculo_2024_2025", "gold_treino_teste", "dq_results"]:
    hist = spark.sql(f"DESCRIBE HISTORY {tabela(nome)} LIMIT 1").first()
    resumo.append({"tabela": tabela(nome), "linhas": spark.table(tabela(nome)).count(),
                   "versao_delta": hist["version"], "atualizada_em": str(hist["timestamp"])})
display(pd.DataFrame(resumo))