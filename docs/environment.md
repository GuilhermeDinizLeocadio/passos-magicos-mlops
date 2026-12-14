# Ambiente de execução — inventário automático

Gerado por `notebooks/00_environment_check` em 2026-12-14 16:21 (UTC).
Catálogo: `workspace` · Schema: `passos_magicos` · Volume: `/Volumes/workspace/passos_magicos/raw`

| Recurso | Status | Detalhe |
|---|---|---|
| Python | ✅ disponível | 3.12.3 |
| Spark | ✅ disponível | 4.2.0 |
| DATABRICKS_RUNTIME_VERSION | ✅ disponível | client.6.8 |
| pacote mlflow | ✅ disponível | 3.12.0 |
| pacote scikit-learn | ✅ disponível | 1.7.2 |
| pacote pandas | ✅ disponível | 2.3.3 |
| pacote numpy | ✅ disponível | 2.3.4 |
| pacote databricks-sdk | ✅ disponível | 0.122.0 |
| pacote openpyxl | ❌ indisponível | não instalado (instalar via %pip se precisarmos) |
| pacote lightgbm | ❌ indisponível | não instalado (instalar via %pip se precisarmos) |
| pacote xgboost | ❌ indisponível | não instalado (instalar via %pip se precisarmos) |
| pacote shap | ❌ indisponível | não instalado (instalar via %pip se precisarmos) |
| pacote pyyaml | ✅ disponível | 6.0.3 |
| Unity Catalog: catálogos visíveis | ✅ disponível | ['samples', 'system', 'workspace'] |
| Criar schema workspace.passos_magicos | ✅ disponível | workspace.passos_magicos |
| Criar Volume raw | ✅ disponível | /Volumes/workspace/passos_magicos/raw |
| Tabelas Delta gerenciadas | ✅ disponível | escrita/leitura Delta OK (3 linhas) |
| MLflow Experiments | ✅ disponível | run criado e experimento removido (mlflow 3.12.0) |
| Model Registry no Unity Catalog | ✅ disponível | registry_uri=databricks-uc acessível |
| Usuário atual | ✅ disponível | guilhermedinizleocadio@gmail.com |
| Model Serving: listar endpoints (criação real testada na Etapa 8) | ✅ disponível | ['databricks-gpt-oss-120b', 'databricks-gpt-oss-20b', 'databricks-qwen3-next-80b-a3b-instruct', 'databricks-qwen35-122b-a10b', 'databricks-gemma-3-12b', 'databricks-gte-large-en',  |
| Jobs: listar | ✅ disponível | 0 job(s) visíveis |
| Databricks Apps: listar | ✅ disponível | [] |
| Secrets: listar scopes | ✅ disponível | ['passos_magicos'] |
| Secrets: criar scope | ✅ disponível | scope 'passos_magicos' pronto |
| Lakehouse Monitoring (API presente no SDK; teste real na Etapa 10) | ✅ disponível |  |
| Arquivos no Volume raw | ✅ disponível | ['BASE DE DADOS PEDE - DATATHON.xlsx (1021 KB)', 'Datathon Fase 5 Databricks + Passos Mágicos - AI Scientist.pdf (516 KB)', 'PEDE_ Pontos importantes - 2025.pdf (9028 KB)'] |

## Limitações e alternativas

| Recurso | Situação | Alternativa / decisão |
|---|---|---|
| Compute | Somente serverless (environment `client.6.8`, Python 3.12, Spark 4.2) | Todo o pipeline roda em serverless; sem clusters dedicados. |
| MLflow | Pré-instalado como `mlflow-skinny` 3.12.0 | Usado direto; Registry no Unity Catalog (`databricks-uc`). |
| openpyxl | Não pré-instalado | `%pip install openpyxl` no notebook 01 (só leitura do Excel; não entra no modelo). |
| LightGBM / XGBoost / SHAP | Não pré-instalados | Gradient boosting via `HistGradientBoostingClassifier` e explicabilidade via `permutation_importance` (scikit-learn), reduzindo dependências no ambiente de serving. |
| Model Serving | API acessível (endpoints de foundation models listados) | Criação de endpoint para o modelo customizado testada na Etapa 8; se indisponível, fallback de inferência batch documentado, sem alegar deploy em endpoint. |
| Databricks Apps | API acessível, nenhuma app criada | Criação testada na Etapa 9; fallback: notebook com widgets. |
| Jobs | API acessível, nenhum job | Job encadeando os notebooks na Etapa 11. |
| Secrets | Scope `passos_magicos` criado | Host/token do cliente REST via secrets ou variáveis de ambiente, nunca no código. |
| Lakehouse Monitoring | Só a presença da API foi verificada | Testado na Etapa 10; fallback: monitoramento manual (PSI) sobre `inference_log`. |

**Versões de referência para o ambiente local (`requirements.txt`):** Python 3.12 · scikit-learn 1.7.2 · pandas 2.3.3 · numpy 2.3.4 · mlflow 3.12.0 · databricks-sdk 0.122.0 · pyyaml 6.0.3.