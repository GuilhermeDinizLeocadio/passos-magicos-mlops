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