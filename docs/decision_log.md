# Diário de decisões

Registro cronológico das decisões técnicas do projeto, com contexto e justificativa.
Formato: cada entrada tem um ID (`D-XX`), e decisões revisadas apontam para a entrada que as substitui.
Base para o README, o relatório técnico e o vídeo.

---

## D-01 · Ambiente de desenvolvimento: Databricks + VS Code
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** notebooks rodam na Databricks (Free Edition, serverless); `src/`, `tests/`, `docs/` e o cliente REST são editados no VS Code local.
- **Contexto:** o enunciado exige execução na Databricks, mas testes automatizados e um cliente "externo" consumindo o modelo ficam mais realistas fora dela.
- **Alternativas:** tudo na Databricks.
- **Motivo:** `pytest` e cliente REST rodando localmente simulam um sistema externo de verdade; commits locais registram a ordem das decisões (ex.: quality gate antes do treino).
- **Impacto:** regra de edição: notebook se edita na Databricks; docs e código Python, no VS Code. Nunca o mesmo arquivo nos dois lugares ao mesmo tempo.

## D-02 · Fluxo de branches: feature → develop → main
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** uma branch `feature/etapa-XX` por etapa, mergeada na `develop` via Pull Request; `develop` vai para `main` em marcos (`v0.1` dados, `v0.2` modelo e deploy, `v1.0` entrega).
- **Contexto:** projeto individual, mas avaliado em reprodutibilidade e organização.
- **Alternativas:** commits diretos na `main`.
- **Motivo:** histórico limpo por etapa, PRs como evidência de processo, `main` sempre estável para o avaliador.
- **Impacto:** PRs sempre com base `develop` (o GitHub sugere `main` por padrão).

## D-03 · Notebooks em formato `.py` (Databricks source)
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** notebooks salvos como `.py` com cabeçalho `# Databricks notebook source`, e não `.ipynb`.
- **Motivo:** a Databricks abre o arquivo como notebook e o Git mostra as diferenças de forma legível (sem saídas e metadados embutidos).

## D-04 · Integração Git sem tokens
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** Git folder na Databricks autenticado pelo **Databricks GitHub App**, com acesso restrito ao repositório `passos-magicos-mlops` ("Only select repositories").
- **Contexto:** o primeiro push pela Databricks falhou porque a conta estava vinculada, mas o app não estava instalado no repositório.
- **Motivo:** nenhum token pessoal no código nem no workspace (Requisito 10); permissão mínima necessária.

## D-05 · Dados brutos fora do repositório
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** a base Excel e os PDFs ficam no Volume `workspace.passos_magicos.raw`; o `.gitignore` bloqueia `*.xlsx`, `*.csv`, `data/` e `.env`.
- **Motivo:** a base contém dados de alunos; o enunciado pede para não versionar dados pessoais. A origem oficial é o GitHub da FIAP.

## D-06 · Inventário automatizado do ambiente
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** o notebook `00_environment_check` testa cada recurso e grava `docs/environment.md`, preservando a seção manual "Limitações e alternativas".
- **Resultado:** Unity Catalog, Volumes, Delta, MLflow 3.12 (como `mlflow-skinny`), Registry no UC, API de Model Serving, Jobs, Apps e Secrets disponíveis.
- **Motivo:** documentar limitações com evidência, e não por suposição; base honesta para a decisão de deploy (Etapa 8).
- **Observação:** o check inicial do mlflow deu falso negativo (pacote instalado como `mlflow-skinny`); corrigido no notebook.

## D-07 · Só scikit-learn para modelagem e explicabilidade
- **Data:** 14/12/2026 · **Etapa:** 0
- **Decisão:** gradient boosting via `HistGradientBoostingClassifier` e explicabilidade via `permutation_importance`; sem LightGBM, XGBoost ou SHAP.
- **Contexto:** esses pacotes não vêm pré-instalados no serverless.
- **Alternativas:** instalar via `%pip`.
- **Motivo:** menos dependências → endpoint de serving mais leve e com menos risco de falha de ambiente; o volume de dados (~600 linhas) não exige bibliotecas especializadas.

## D-08 · Alvo do modelo: risco de desenvolvimento baixo no ano seguinte (alvo B)
- **Data:** 16/12/2026 · **Etapa:** 1
- **Decisão:** `risco_desenvolvimento_t1 = 1` se o INDE do aluno em t+1 ficar abaixo do **percentil 25 do INDE do próprio ano t+1** (entre alunos das fases 0–7).
- **Contexto:** a base não traz um rótulo pronto de "precisa de acompanhamento".
- **Alternativas:** A) defasagem ≤ −2 em t+1; C) Ponto de Virada; evasão; score não preditivo.
- **Motivo:** o INDE agrega todas as dimensões (acadêmica, engajamento, psicossocial, psicopedagógica); tem mais positivos (164 no treino, 175 no teste); prevalência estável (26–29%); a regra simples acerta só 39–50% dos casos, o que deixa espaço para o modelo agregar valor.
- **Impacto:** `docs/problem_definition.md`; `notebooks/00b_target_analysis` (seção 6).

## D-09 · Corte relativo ao ano (percentil), e não fixo
- **Data:** 16/12/2026 · **Etapa:** 1
- **Decisão:** corte do alvo = p25 do INDE do ano (2023: 6,724 · 2024: 6,768).
- **Motivo:** os cortes de Pedra mudam a cada ano (média ± 1σ); um corte fixo não seria comparável entre anos.

## D-10 · Alvos rejeitados
- **Data:** 16/12/2026 · **Etapa:** 1
- **Ponto de Virada:** rótulo só em 2022 → impossível formar par t→t+1 ou validar no tempo.
- **Evasão:** sem rótulo (`Ativo/Inativo` 100% "Cursando"); sumir da planilha não é evasão. Inventar o rótulo violaria o enunciado.
- **Defasagem severa (A):** mede uma dimensão só, depende da decisão administrativa de promoção de fase e é quase determinada pela defasagem atual; prevalência instável (17% → 8%). Mantida como alternativa documentada.

## D-11 · População restrita às fases 0–7
- **Data:** 16/12/2026 · **Etapa:** 1
- **Decisão:** só alunos nas fases 0 a 7 no ano t **e** em t+1, com INDE preenchido nos dois anos (570 pares de treino, 678 de teste).
- **Motivo:** universitários e formados (fases ≥ 8) seguem outra fórmula de INDE e outra lógica de defasagem; INDE ausente ou "INCLUIR" impede definir o alvo.

## D-12 · Validação temporal: treino 2022→2023, teste 2023→2024
- **Data:** 16/12/2026 · **Etapa:** 1
- **Decisão:** treino e ajuste em 2022→2023, com validação cruzada agrupada por aluno; teste **uma única vez** em 2023→2024.
- **Alternativas:** split aleatório de todos os pares.
- **Motivo:** no split aleatório, o mesmo aluno aparece no treino e no teste, e o resultado fica otimista demais. O split temporal simula o uso real: treinar com o passado e prever o ano seguinte.

## D-13 · RA de 2025: vínculo alternativo e uso só para drift
- **Data:** 16/12/2026 · **Etapa:** 1
- **Decisão:** não juntar 2024 e 2025 pelo RA (renumerado: INDE confere em só 0,3%). O vínculo alternativo (INDE 24 + gênero + data de nascimento) encontra 751 pares 1:1 (99,9% de match), mas o par 2024→2025 é usado **só para a demonstração de drift**.
- **Motivo:** a reestruturação das fases em 2025 muda a régua da defasagem (a "piora" salta para 49% sem que os alunos tenham piorado); treinar ou testar nesse par mediria a mudança de metodologia, e não os alunos.
- **Privacidade:** data de nascimento usada só como chave de vínculo dentro do notebook; não vai para nenhuma tabela nem para o modelo.


## D-14 · Transformações em pandas dentro do notebook
- **Data:** 21/12/2026 · **Etapa:** 2
- **Decisão:** a lógica de harmonização e os checks são funções pandas em `src/data.py`; o notebook só lê e grava as tabelas Delta com Spark.
- **Alternativas:** transformações em PySpark.
- **Motivo:** a base tem ~4 mil linhas (pandas é mais simples e rápido nesse volume); funções puras podem ser testadas com `pytest` fora da Databricks.

## D-15 · Bronze sem transformação, tudo como texto
- **Data:** 21/12/2026 · **Etapa:** 2
- **Decisão:** uma tabela por aba (`bronze_pede_AAAA`), com todas as colunas como texto, nomes sanitizados (sem espaço e acento) e metadados `_source_file`, `_sheet`, `_ingested_at`.
- **Motivo:** Delta não aceita espaços e acentos em nomes de coluna; guardar como texto preserva valores como "INCLUIR" e datas, que seriam perdidos numa conversão automática de tipos.

## D-16 · Privacidade na silver
- **Data:** 21/12/2026 · **Etapa:** 2
- **Decisão:** nome, avaliadores, escola e data de nascimento ficam só na bronze (dado bruto de acesso restrito) e nunca entram na silver; o RA vira `ra_hash` (SHA-256 com salt guardado no Databricks Secrets, scope `passos_magicos`, chave `ra_salt`).
- **Detalhe:** o RA de 2025 recebe o prefixo `pede2025:` antes do hash, para que o "RA-1" de 2025 nunca colida com o "RA-1" de 2022 (são alunos diferentes).
- **Garantia:** check crítico `pii_ausente` na silver e `gold sem PII e sem dados de t+1` na gold.

## D-17 · Correções de qualidade aplicadas
- **Data:** 21/12/2026 · **Etapa:** 2
- **Idades gravadas como data (2023, 399 linhas):** o Excel converteu o número em data (`1900-01-08` = 8 anos) → convertido de volta.
- **Indicadores entre 10 e 10,05 (IPV 2023: 26 linhas; IAA 2024: 122 linhas):** arredondamento da planilha → ajustado para 10. Acima de 10,05 o check crítico interrompe o pipeline.
- **"INCLUIR" na Pedra (2024, 38 linhas):** marcador administrativo → nulo.
- **Categorias padronizadas:** gênero (F/M), instituição (pública, privada, concluiu EM ou superior, outros), Pedra (com e sem acento), fase e fase ideal (texto → número).
- **Registro:** cada transformação, com motivo e linhas afetadas, fica em `silver_transform_log`.

## D-18 · Colunas descartadas da silver
- **Data:** 21/12/2026 · **Etapa:** 2
- `Turma`: desnecessária (a fase é extraída da coluna Fase).
- `Cg`, `Cf`, `Ct`: rankings derivados do INDE do próprio ano.
- `Rec Av*`, `Rec Psicologia`: só em 2022 e influenciam a fase do ano seguinte (risco de leakage).
- `Indicado`, `Atingiu PV`, `Destaque*`: só em 2022.
- `Ativo/Inativo`: 100% "Cursando", sem informação.
- Históricos `Pedra 20–24` e `INDE 22–24`: já representados pelas linhas dos anos anteriores, **exceto a Pedra do ano anterior**, mantida como `pedra_ano_anterior` (disponível em todos os anos e conhecida no momento da previsão).

## D-19 · Checks críticos x alertas
- **Data:** 21/12/2026 · **Etapa:** 2
- **Críticos (interrompem o pipeline):** schema, ausência de PII, duplicatas (ra_hash, ano), chaves nulas, faixas (indicadores 0–10, idade 5–30, defasagem −8 a 5), distribuição do alvo (10% a 50%), um par por aluno na gold.
- **Alertas (registram e seguem):** % de nulos > 50%, IDA divergente da média das notas, Pedra incoerente com o INDE.
- **Alertas esperados na primeira execução (5):** IPP 100% nulo em 2022 (indicador não existia) e Inglês 55–67% nulo (nem todas as fases têm Inglês). Tratados na Etapa 3 (imputação + flag de nulo).
- **Resultado:** silver 135 checks e gold 5 checks, 0 falhas críticas.

## D-20 · Gold: um par por aluno e por ano, sem dados de t+1
- **Data:** 21/12/2026 · **Etapa:** 2
- **Decisão:** `gold_treino_teste` guarda as features do ano t, o `alvo`, `ano_referencia`, `ano_alvo`, `uso` (treino/teste) e `corte_p25_alvo`. O INDE e a fase de t+1 são usados para calcular o alvo e **descartados** em seguida.
- **Motivo:** nenhuma informação do ano t+1 pode ficar disponível como feature (prevenção de leakage).
- **Resultado:** 570 pares de treino (164 positivos) e 678 de teste (175 positivos), idênticos à análise da Etapa 1.