# Pacote compacto v2: nova base de internals

Esta versão adota o antigo `enhanced` como pacote base para os próximos testes. Os exemplos são **sintéticos**, não dados medidos. As duas fórmulas e os valores ilustram o formato; não representam uma seleção real de até 50 grupos. Não houve execução de solver, LLM ou jobs novos nesta etapa.

## Arquivos principais

- `enhanced.json`: pacote completo no novo formato.
- `enhanced_without_complement.json`: o mesmo `base`, com `complement: null`.
- `no_internals.json`: `null`; nenhum bloco de internals é serializado.
- Os três `.llm.txt` mostram os blocos de feedback que seriam inseridos no prompt, sem o programa/diagnóstico convencionais.
- `shared-system.txt`: prompt completo comum aos três braços.
- `feedback-instructions.txt`: apenas a parte nova de interpretação dos internals.
- `packet.schema.json`: esquema proposto para este formato.
- `protocol.json`: proveniência das estatísticas, mudanças e invariantes.

## Mudanças no pacote

1. Removidos os campos constantes `scope`, `query_to_source_alignment` e `absence_meaning`. Suas qualificações continuam no prompt, e devem continuar na auditoria de coleta.
2. Removido `observed_exact_formula_events` das fórmulas selecionadas. O contador único por quantificador agora fica em `quantifier_metrics.observed_instantiation_events` e vem do trace Scope. Se indisponível, será `null`; não se troca silenciosamente por um contador API.
3. `scope_metrics` virou `quantifier_metrics`, mantendo contagem, custo médio e multiplicatividade.
4. `scope_statistics` foi incorporado a `statistics`. Não há mais dois objetos de estatísticas por consulta.
5. Removida a estatística API `quant instantiations`. São mantidos os contadores específicos do trace, como `ematching_quantifier_events`, `mbqi_events` e o total amplo `instantiations`.
6. Removidos `observed_instances` e `saved_instances` da consulta. Eram contagens de coleta API, anteriores à seleção final; devem permanecer na auditoria, não como um segundo total de instanciações no feedback. O número de amostras expostas é o tamanho de cada `instances`.
7. Removidos os dois contadores zero redundantes das fórmulas sem eventos. `observation_status: no_event_observed` mantém essa informação e o prompt explica seu critério.
8. O braço sem complemento retira **todo o bloco**, incluindo inventário e exemplos de termos; não apenas a lista de fórmulas.

As amostras e as variáveis/substituições continuam sendo dados do callback API; as métricas por quantificador vêm do trace Scope. Unificar o formato não transforma esses dados em uma só busca. Mesma fórmula é associada entre os canais somente quando a correspondência é inequívoca.

Os campos `statistics.instantiations` e `statistics.ematching_quantifier_events` **não são duplicatas**: um conta registros de instanciação amplos, e o outro eventos de matching de quantificadores. Não devem ser interpretados como duas estimativas intercambiáveis de uma mesma quantidade. Subconjuntos como `given_equalities_nontrivial` também não são duplicatas do total. A origem fixa de cada campo está no prompt e em `protocol.json`, sem repetir etiquetas em todos os pacotes.

Neste exemplo, `multiplicativity` é `null` nas duas fórmulas: seus padrões simples não fornecem o denominador informativo no algoritmo utilizado. Os valores numéricos anteriores eram fictícios; o exemplo foi ajustado para não sugerir uma medição multiplicativa calculável desses padrões. Uma multiplicatividade numérica pode aparecer em dados reais quando houver entradas de matching contáveis, especialmente em multi-patterns.

## Prompt

O trecho sobre tarefa, ações, catálogo/NLA, preservação e três propostas foi mantido exatamente igual ao prompt anterior. Foi substituída somente a parte opcional sobre feedback, removendo referências a campos antigos, fragmentos SMT e listas de comportamentos/grafos não apresentados nestes três braços.

O texto novo explica todas as estatísticas entregues, diferencia os dois canais de medição, descreve `quantifier_metrics` e o complemento e dá orientações limitadas a reparos verificáveis. Não pede justificativa nem raciocínio ao modelo. A resposta permanece `mechanism`, `statements`, `law`, `nla`.

## Comparação proposta

| Braço | Feedback |
|---|---|
| Sem internals | Nenhum bloco; mesmo prompt convencional e mesmo system. |
| Base completa (enhanced) | Seletor novo, contagens/métricas por quantificador, estatísticas unificadas, amostras e complemento. |
| Base sem complemento | Mesmo conteúdo de `base`, sem `<complementary_internals>`. |

Manter candidatos, seeds, avaliador e três propostas iguais. No Solver Needs, o feedback está disponível antes da primeira proposta. Não repor com grupos/instâncias adicionais o espaço liberado ao remover o complemento. Manter 65.536 tokens de contexto e 4.096 reservados para saída, com cortes estruturados auditados se necessário.

Os arquivos completos dos dois pacotes têm `base` idêntico. Cortes de contexto posteriores podem alterar essa igualdade na exposição efetiva; isso precisa continuar sendo auditado.

Estes arquivos são a proposta de formato e prompt, **não uma alteração dos runners dos quatro braços já executados**. A execução dos três braços com esse formato ainda precisa ser implementada.
