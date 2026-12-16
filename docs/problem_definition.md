# Definição do problema e do alvo (Requisito 1)

> Evidências: `notebooks/00b_target_analysis` (seções 2 a 6) e `docs/evidencias/01_*.png`.

## 1. Objetivo
Apoiar a equipe pedagógica da Associação Passos Mágicos a **identificar, ao fim de cada ciclo de avaliação, alunos com maior chance de ficar entre os de menor desenvolvimento global no ano seguinte**, para priorizar conversas com psicopedagogia e coordenação.
A previsão é um **sinal de apoio à investigação pedagógica**, nunca um rótulo definitivo nem substituto da avaliação humana.

## 2. Variável-alvo (definição operacional)
`risco_desenvolvimento_t1 = 1` se **INDE do aluno no ano t+1 < percentil 25 do INDE do ano t+1**, calculado entre alunos das fases 0 a 7 daquele ano; caso contrário, `0`.

| Ano t+1 | Corte p25 do INDE |
|---|---|
| 2023 | 6,724 |
| 2024 | 6,768 |

**Por que um corte relativo ao ano:** os cortes de Pedra (Quartzo, Ágata…) são recalculados a cada ano (média ± 1 desvio-padrão), então um corte fixo não é comparável entre anos. O percentil do próprio ano mantém o significado constante: "estar entre os 25% de menor INDE da turma daquele ano".

## 3. População e unidade de análise
- **Unidade de análise:** aluno-ano (um par "situação no ano t → resultado no ano t+1").
- **População:** alunos nas **fases 0 a 7** (estrutura de fases até 2024) **no ano t e no ano t+1**, com INDE preenchido nos dois anos.
- **Exclusões e motivo:** universitários/formados (fases ≥ 8) seguem fórmula de INDE e lógica de defasagem diferentes; INDE ausente ou "INCLUIR" impede definir o alvo.

| Par | Pares vinculados | População final | Positivos | Prevalência | Uso |
|---|---|---|---|---|---|
| 2022 → 2023 | 600 | 570 | 164 | 28,8% | Treino + validação cruzada agrupada por aluno |
| 2023 → 2024 | 706 | 678 | 175 | 25,8% | **Teste, usado uma única vez** |
| 2024 → 2025 | 751 (vínculo alternativo) | — | — | — | Só demonstração de drift (ver §8) |

## 4. Momento da previsão
**No fechamento da avaliação PEDE do ano t**, para planejar o acompanhamento do ano t+1.
Consequência: só podem ser usadas como features informações **conhecidas até o fim do ano t**. Nada do ano t+1 entra no modelo.

## 5. Hipótese de uso
A equipe recebe, por aluno, uma probabilidade e uma faixa de atenção (baixa, média, alta) com os principais fatores. Alunos em faixa alta são **candidatos a uma conversa** com psicopedagogia/coordenação. A decisão final é sempre humana.

## 6. Baseline de negócio (o que a ONG faria sem ML)
Regra: "sinalizar alunos com **INDE atual abaixo do p25 do ano atual**".

| Par | Sinalizados | Recall | Precisão |
|---|---|---|---|
| 2022 → 2023 | 93 | 0,39 | 0,69 |
| 2023 → 2024 | 140 | 0,50 | 0,62 |

A regra encontra só cerca de metade dos alunos que de fato estarão no grupo de risco. O modelo precisa superá-la no quality gate (`docs/quality_gate.md`).

## 7. Alvos considerados e rejeitados

| Candidato | Resultado | Motivo |
|---|---|---|
| **A. Defasagem ≤ −2 no ano seguinte** | Alternativa não escolhida | Mede só uma dimensão (idade × fase), que depende em parte da decisão administrativa de promover de fase; a defasagem atual quase determina a futura (regra simples com recall 0,53–0,64), deixando pouco espaço para o modelo; prevalência instável (17% → 8%). |
| **C. Ponto de Virada (`Atingiu PV`)** | Rejeitado | Rótulo existe **apenas em 2022** → impossível formar pares t→t+1 ou validar no tempo. |
| **Evasão** | Rejeitado | Não há rótulo (`Ativo/Inativo` = 100% "Cursando"); ausência no ano seguinte pode ser formatura, renumeração ou outra causa. Inventar o rótulo violaria o enunciado. |

## 8. Limitações do dataset
- **Amostra pequena:** 570 pares de treino e 164 positivos → métricas com variância alta; intervalos e CV agrupada serão reportados.
- **RA renumerado em 2025:** o INDE 24 da aba 2025 confere com o INDE 2024 em só 0,3% dos alunos com o mesmo RA. Vínculo alternativo (INDE 24 + gênero + data de nascimento) encontra 751 pares 1:1 (99,9% de match). Data de nascimento usada **só como chave de vínculo**, nunca como feature.
- **Reestruturação das fases em 2025:** muda a fase ideal/efetiva e, portanto, a defasagem (a "piora" salta para 49% em 2024→2025 sem que os alunos tenham piorado). Por isso 2024→2025 **não** é usado para treino nem teste; serve como caso real de **drift** no monitoramento.
- **INDE é relativo e composto:** a fórmula do INDE muda por fase (Casa Mágica e universitários têm pesos próprios em 2025), motivo da restrição às fases 0–7.
- **Indicadores com nulos:** IPP não existe em 2022; IPV/IPP têm nulos em 2023 e 2024 → tratados na Etapa 2 (imputação + flag de nulo).

## 9. O que o modelo **não** faz
- Não diagnostica, não rotula e não decide nada sobre um aluno.
- Não estima causa: um indicador associado ao risco **não** é causa do risco.
- Não deve ser usado para excluir, punir, ranquear publicamente ou decidir bolsas.
- Não usa nome, data de nascimento, escola, avaliadores, gênero ou instituição de ensino como preditores (gênero e instituição só na auditoria de vieses).