# Solver Needs: quatro braços de feedback estruturado

Modelo: Qwen2.5-Coder-14B-Instruct sem adapter. Seleção: todos os 462 problemas,
na ordem dos 100 IDs congelados em `configs/solver-needs-tasks100.json`, seguidos
dos 362 de `configs/solver-needs-tasks-remaining362.json`. Os IDs são salvos no
manifest; a preparação exige a presença dos 462 candidatos na origem.
Três propostas por tarefa e braço, com seed base 20261018 por padrão.

| Braço | Conteúdo |
|---|---|
| `no_internals` | Programa, diagnóstico, contexto-fonte e catálogo |
| `quantifiers` | Acima + fragmento SMT, estatísticas Z3, métricas/comportamentos SMT Scope e até 50 grupos |
| `instances` | Mesmo núcleo + até três eventos distintos por grupo |
| `instances_unobserved` | Mesmo núcleo com eventos + até 20 fórmulas da entrada sem eventos observados |

## Configuração e avaliação

Os limites das execuções Base24k + complement16k foram conferidos nos manifests:
**61.440 tokens de contexto total e 4.096 tokens máximos de saída**, deixando até
57.344 tokens para a entrada completa. O modelo mantém YaRN fator 2 sobre 32.768
posições e as configurações de inferência copiadas do manifest de origem.

Não há cotas de tokens por bloco de internals. A montagem verifica o prompt
inteiro com o tokenizer do modelo e reserva sempre os 4.096 tokens de saída.
Cada fragmento SMT tem teto próprio de 4.096 tokens, por consulta, com até três
consultas SAT/UNKNOWN. Logo, os três fragmentos podem somar até 12.288 tokens.

O prompt de sistema é o mesmo nos quatro braços e explica todos os campos como
opcionais. Não pede explicação textual. A resposta continua no protocolo dos
experimentos padronizados do modelo base:

```json
{"mechanism":"NLA","statements":"assert(...);","law":null,"nla":true}
```

Todos os campos são obrigatórios. `mechanism` é uma hipótese, não uma condição de
sucesso. `statements` substitui integralmente o slot de prova atual; não é arquivo
completo nem a interface multi-edit dos modelos finetunados. `nla=true` habilita
explicitamente `--smt-option smt.arith.nl=true`. `law` aceita um lema do catálogo,
verificado pelo Verus. O parser e a transformação são os de
`solver_needs_study.actions`; a verificação é a mesma `StudyVerifier`.
Nenhum rótulo do artigo nem assertion de referência é enviado ao modelo.

## Seleção e comparabilidade

A preparação coleta as mesmas evidências iniciais uma única vez e monta os
quatro pacotes para cada um dos 462 problemas. Constrói primeiro o núcleo do braço `instances`, incluindo o
espaço para eventos. O braço `quantifiers` remove apenas `instances`. O braço
`instances_unobserved` acrescenta o complemento apenas no espaço restante, sem
retirar fórmulas ou eventos do núcleo. O braço sem internals usa o mesmo prompt
de instruções. As primeiras respostas são independentes porque o feedback difere.

Depois de uma falha, cada braço usa seu próprio candidato atual e diagnóstico,
como nos reparos anteriores. A mesma regra de montagem é reaplicada, mas não se
afirma que candidatos divergentes tenham os mesmos quantificadores nas propostas
seguintes. Mesmo quando o modelo não muda o programa, uma proposta é consumida.

Prioridade: fórmulas de comportamentos detectados, confirmados antes de suspeitos,
com alternância entre comportamentos; depois alternância entre relevância para o
programa e atividade da busca. A segunda lista alterna rankings por contagem,
custo médio e multiplicatividade. Duplicatas não consomem vagas. Vagas não usadas
passam à outra lista; axiomas genéricos de representação ficam por último no
preenchimento residual. O teto 50 vale para o pacote inteiro, não por consulta.
Os eventos são desduplicados e preenchidos em rodadas: uma instância por grupo,
depois a segunda e a terceira, sempre respeitando o contexto.

O fragmento é a última asserção ativa antes do `check-sat`, considerando push/pop.
Se não couber, são mostrados início e fim, com omissão explícita e `complete=false`.
Não é declarado equivalente à consulta inteira nem precisamente alinhado à linha
que falhou. Os blocos de quantificador não repetem `patterns_smt` nem
`exposed_instances`. Triggers podem permanecer dentro de `quantifier_smt`.

## Coleta e custo

Há dois replays de diagnóstico por consulta, ambos limitados a 5 segundos no Z3:
o replay API preserva o callback `inst` e o inventário do AST; o replay com
`proof=true trace=true` fornece as métricas do SMT Scope. Habilitar prova completa
altera os hints do callback, razão para manter as duas coletas separadas.
Ambos precisam concordar com o resultado original. A concordância não estabelece
identidade das buscas.

A associação exige fórmula estruturalmente correspondente, preservando padrões
e pesos, com normalização de nomes ligados, `let`, metadados e a grafia `-1` /
`(- 1)`. Nunca associa apenas por `qid`. Correspondências ambíguas ou inexistentes
ficam registradas. Uma fórmula do trace pode ter contagem positiva e amostra
vazia de instâncias se não houver associação inequívoca ao replay API.

SMT Scope usa o commit `665f9263c6102ff63494dafb39976d015c675951`. O script baixa
e compila a biblioteca em cache uma vez, usando somente o exportador de métricas
otimizado, sem GUI nem exportação de grafos. Os traces são temporários em scratch
nativo; métricas, callbacks, inventários e auditorias ficam salvos no estudo.
Limites técnicos da coleta: 128 MiB por arquivo, 3 GiB virtuais por subprocesso,
25 s de parede para o worker API e 30 s para o parser/exportador. Fórmulas muito
grandes podem ser omitidas pela coleta; isso é diferente de uma cota de tokens
do pacote. Não atualize o código durante a execução: hashes protegem a retomada.

## Submeter na infra

Atualize `scope_ablation/`, `tools/smt_scope_ablation_export/`, os scripts novos
em `scripts/`, `scripts/slurm/` e `scripts/cluster/`. A origem padrão é o conjunto
congelado já usado nos controles, `data/solver-needs-feedback-controls462`, com
`manifest.json` e `cases/`. O script não precisa do checkout local `references/`:
ele obtém a versão fixada do SMT Scope automaticamente.

Na raiz do repositório, para L40S e QoS high:

```bash
bash scripts/submit_scope_ablation.sh --gpu L40S --qos high
```

Para A100 e QoS low:

```bash
bash scripts/submit_scope_ablation.sh --gpu A100 --qos low
```

Isso submete uma preparação CPU na `high_performance`, quatro jobs de inferência
com `afterok` da preparação (uma GPU por braço), e um relatório CPU após os jobs.
São 64G de RAM por job de inferência, ajustáveis por `EVAL_RAM`; preparação usa
32G. Slurm pode enfileirar parte dos quatro braços conforme os limites de QoS.
Nenhum nó específico é fixado. Os defaults de tempo são 12h para preparação e
2 dias para avaliação, ajustáveis por `PREP_TIME` e `EVAL_TIME`.

Para preparar primeiro e avaliar depois:

```bash
bash scripts/submit_scope_ablation.sh --stage prepare --qos high
# Depois da conclusão bem-sucedida:
bash scripts/submit_scope_ablation.sh --stage run --gpu L40S --qos high
```

Para retomar um único braço, preservando o diretório:

```bash
bash scripts/submit_scope_ablation.sh --stage run --arm instances --gpu A100 --qos high
```

Para gerar somente o relatório, inclusive de execução parcial:

```bash
bash scripts/submit_scope_ablation.sh --stage report --qos low
```

Outras opções: `--output DIR`, `--source DIR`, `--seed N`. Use outro `--output`
para mudar a configuração ou o código; não misture resultados de versões.

## Onde olhar

Resultado padrão: `results/solver-needs-scope-ablation462/`. Este é um diretório
novo, separado do experimento anterior de 100 problemas. Não reutilize o diretório
antigo com esta implementação: os hashes e a seleção mudaram. Os relatórios usam
o número de IDs do manifest como denominador, inclusive para resultados parciais.

* `inputs/manifest.json`: IDs, limites, prompt/código, hashes e disponibilidade.
* `inputs/packets/ID.json`: os quatro pacotes iniciais construídos da mesma evidência.
* `inputs/initial/ID/scope-evidence.json`: coleta inicial completa e auditoria.
* `ARM/ID/attempt_01/request.json`: prompt real enviado ao modelo.
* `ARM/ID/attempt_01/exposure.json`: pacote exposto e contadores de seleção.
* `ARM/ID/attempt_01/response.json`: resposta original e contagens de tokens.
* `comparison.md` / `comparison.json`: comparação final ou parcial.
* `logs/scope-ablation-submission-*.tsv`: IDs dos jobs submetidos.

## Validação local

Onze testes passaram, incluindo seleção dos 462 IDs, denominadores de relatórios
parciais, orçamento global, preservação do núcleo entre
braços, prioridade dos comportamentos, escopos SMT, associação estrutural e
retomada de três propostas com ativação de NLA (modelo/verificador simulados).
O exportador foi compilado em release com dependências fixadas. A integração real
Z3/SMT Scope foi testada no WSL em um controle e duas consultas reais: associação
de instâncias em 1/1, 15/16 e 65/69 fórmulas ativas do trace, sem erros de callback.
Os casos restantes não foram ligados por aproximação. Os relatórios estão em
`analysis/scope-ablation-integration*/`. Scripts passaram por `bash -n`.
Não houve inferência local do Qwen nem submissão real ao cluster nesta validação.
