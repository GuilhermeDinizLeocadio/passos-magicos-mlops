# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 00 · Inventário do ambiente
# MAGIC Testa os recursos disponíveis neste workspace (Free Edition) e grava o resultado em `docs/environment.md`.
# MAGIC Rode com **Run all**. É idempotente: pode rodar quantas vezes quiser.

# COMMAND ----------

import os, sys, datetime, itertools
from importlib.metadata import version, PackageNotFoundError

resultados = []  # (recurso, status, detalhe)

def registrar(recurso, ok, detalhe=""):
    status = "✅ disponível" if ok else "❌ indisponível"
    detalhe = str(detalhe).replace("\n", " ")[:180]
    resultados.append((recurso, status, detalhe))
    print(f"{status:16} | {recurso} | {detalhe}")

def checar(recurso, fn):
    try:
        registrar(recurso, True, fn())
    except Exception as e:
        registrar(recurso, False, f"{type(e).__name__}: {e}")

# COMMAND ----------

# MAGIC %md ## 1. Runtime e pacotes

# COMMAND ----------

registrar("Python", True, sys.version.split()[0])
registrar("Spark", True, spark.version)
registrar("DATABRICKS_RUNTIME_VERSION", True, os.environ.get("DATABRICKS_RUNTIME_VERSION", "n/d"))

for pkg in ["mlflow", "scikit-learn", "pandas", "numpy", "databricks-sdk",
            "openpyxl", "lightgbm", "xgboost", "shap", "pyyaml"]:
    v = None
    for nome in (pkg, f"{pkg}-skinny"):
        try:
            v = version(nome)
            break
        except PackageNotFoundError:
            pass
    registrar(f"pacote {pkg}", v is not None, v or "não instalado (instalar via %pip se precisarmos)")

# COMMAND ----------

# MAGIC %md ## 2. Unity Catalog: catálogo, schema, volume e Delta

# COMMAND ----------

CATALOG = spark.sql("SELECT current_catalog()").first()[0]
SCHEMA = "passos_magicos"
VOLUME_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/raw"

checar("Unity Catalog: catálogos visíveis",
       lambda: [r[0] for r in spark.sql("SHOW CATALOGS").collect()])
checar(f"Criar schema {CATALOG}.{SCHEMA}",
       lambda: spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}") and f"{CATALOG}.{SCHEMA}")
checar("Criar Volume raw",
       lambda: spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.raw") and VOLUME_PATH)

def teste_delta():
    t = f"{CATALOG}.{SCHEMA}._env_check"
    spark.range(3).write.mode("overwrite").saveAsTable(t)
    n = spark.table(t).count()
    spark.sql(f"DROP TABLE {t}")
    return f"escrita/leitura Delta OK ({n} linhas)"
checar("Tabelas Delta gerenciadas", teste_delta)

# COMMAND ----------

# MAGIC %md ## 3. MLflow: experimentos e Model Registry no UC

# COMMAND ----------

import mlflow
from mlflow import MlflowClient

USER = spark.sql("SELECT current_user()").first()[0]

def teste_experimento():
    exp = mlflow.set_experiment(f"/Users/{USER}/_env_check")
    with mlflow.start_run(run_name="env_check"):
        mlflow.log_param("teste", 1)
    mlflow.delete_experiment(exp.experiment_id)
    return f"run criado e experimento removido (mlflow {mlflow.__version__})"
checar("MLflow Experiments", teste_experimento)

def teste_registry_uc():
    mlflow.set_registry_uri("databricks-uc")
    MlflowClient().search_registered_models(max_results=5)
    return "registry_uri=databricks-uc acessível"
checar("Model Registry no Unity Catalog", teste_registry_uc)

# COMMAND ----------

# MAGIC %md ## 4. Serviços da plataforma (via databricks-sdk)

# COMMAND ----------

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()

checar("Usuário atual", lambda: w.current_user.me().user_name)
checar("Model Serving: listar endpoints (criação real testada na Etapa 8)",
       lambda: [e.name for e in itertools.islice(w.serving_endpoints.list(), 10)])
checar("Jobs: listar", lambda: f"{len(list(itertools.islice(w.jobs.list(), 10)))} job(s) visíveis")
checar("Databricks Apps: listar", lambda: [a.name for a in itertools.islice(w.apps.list(), 10)])
checar("Secrets: listar scopes", lambda: [s.name for s in w.secrets.list_scopes()])

def teste_scope():
    if "passos_magicos" not in [s.name for s in w.secrets.list_scopes()]:
        w.secrets.create_scope(scope="passos_magicos")
    return "scope 'passos_magicos' pronto"
checar("Secrets: criar scope", teste_scope)

registrar("Lakehouse Monitoring (API presente no SDK; teste real na Etapa 10)",
          hasattr(w, "quality_monitors"), "")

# COMMAND ----------

# MAGIC %md ## 5. Arquivos no Volume raw

# COMMAND ----------

checar("Arquivos no Volume raw",
       lambda: [f"{f.name} ({f.size/1024:.0f} KB)" for f in dbutils.fs.ls(VOLUME_PATH)] or "vazio — fazer upload")

# COMMAND ----------

# MAGIC %md ## 6. Grava `docs/environment.md`

# COMMAND ----------

destino = os.path.abspath(os.path.join(os.getcwd(), "..", "docs", "environment.md"))
MARCADOR = "## Limitações e alternativas"
secao_manual = f"{MARCADOR}\n\n_Preencher após a análise do inventário._\n"
if os.path.exists(destino):
    atual = open(destino, encoding="utf-8").read()
    if MARCADOR in atual and "_Preencher após" not in atual:
        secao_manual = atual[atual.index(MARCADOR):]

linhas = [
    "# Ambiente de execução — inventário automático",
    "",
    f"Gerado por `notebooks/00_environment_check` em {datetime.datetime.now():%Y-%m-%d %H:%M} (UTC).",
    f"Catálogo: `{CATALOG}` · Schema: `{SCHEMA}` · Volume: `{VOLUME_PATH}`",
    "",
    "| Recurso | Status | Detalhe |",
    "|---|---|---|",
    *[f"| {r} | {s} | {d.replace('|', '/')} |" for r, s, d in resultados],
    "",
    secao_manual,
]
md = "\n".join(linhas)
try:
    with open(destino, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"✅ Gravado em {destino}")
except Exception as e:
    print(f"⚠️ Não consegui gravar ({e}). Copie o markdown abaixo para docs/environment.md:\n")
    print(md)