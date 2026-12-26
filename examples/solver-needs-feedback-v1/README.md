# Cinco braços: proposta de formato de feedback

Estes arquivos são **simulações de estrutura**, com fórmulas pequenas e valores fictícios. Não são evidência de uma execução de Verus/Z3/Scope e não representam os resultados recentes. Os dois grupos mostrados são uma ilustração abreviada, não a saída real dos seletores. Na avaliação, os limites continuam sendo até 50 grupos por proposta, três instâncias por grupo, três consultas e 20 fórmulas sem eventos observados. Os grupos são identificados por consulta + fórmula, não por variável quantificada.

## Arquivos para abrir

| Arquivo JSON | Conteúdo |
|---|---|
| `00_no_internals.json` | `null`: nenhum bloco interno é enviado. |
| `01_base_inline.json` | Seleção antiga, estatísticas API, fórmulas e instâncias, contagens junto das fórmulas e complemento sem eventos. |
| `02_enhanced.json` | Seletor novo, contagens inline, métricas Scope por fórmula e totais Scope por consulta, mantendo o complemento. |
| `03_enhanced_without_unobserved.json` | Cópia do pacote acrescido, esvaziando apenas `quantifiers_without_observed_events`. |
| `04_enhanced_with_query_fragment.json` | Cópia do pacote acrescido, acrescentando somente `query_fragment`. |

Os arquivos `.llm.txt` mostram exatamente a serialização **do bloco de feedback ilustrativo**, com os delimitadores já usados pelo projeto: `<solver_internals>` e `<complementary_internals>`. Não são prompts completos: programa, diagnóstico, slot, catálogo e histórico continuam no prompt convencional. `00_no_internals.llm.txt` está vazio intencionalmente; nem um bloco "internals ausentes" é acrescentado.

`shared-system.txt` é a cópia do prompt comum do último experimento, reconstruída a partir dos inputs salvos e do mesmo `packet_components/prompt.txt`, incluindo a correção para três propostas. Não escrevi um prompt novo para cada braço. `protocol.json` registra hashes, limites e duas sementes propostas. As sementes ainda não foram executadas.

`illustrative-query.smt2` existe apenas para tornar verificável o `query_sha256` usado nas simulações. **Esse arquivo completo não é enviado ao modelo**. Só o braço 4 mostra sua última assertion ativa. Os números dos exemplos não foram obtidos executando esse arquivo.

## Estrutura a manter

O envelope continua sendo `{"base": ..., "complement": ...}`. O modelo recebe apenas os dois blocos serializados, sem nomes de braço, sementes, rótulo do artigo ou solução. Identidades e auditoria da execução ficam fora do feedback.

Dentro de cada consulta, mantemos as sete estatísticas API. Dentro de cada quantificador, `observed_exact_formula_events` contém a contagem exata do callback API. O antigo `observed_profile_for_base_groups` não é duplicado em uma tabela separada. `instances` contém até três pares de termos de substituição e literais de cláusula.

Nos pacotes acrescidos, `scope_metrics` contém a contagem do trace Scope, custo médio e multiplicatividade. Essas contagens podem diferir das contagens API porque pertencem a replays distintos. `scope_statistics` agrega as métricas Scope daquela consulta, sem somar consultas diferentes. Não há grafos neste formato.

Os padrões e qids continuam disponíveis na própria `quantifier_smt`. Não acrescentamos `patterns_smt` nem `exposed_instances`: o número de amostras é o tamanho de `instances`. Campos opcionais ausentes ou `null` não significam zero.

O complemento contém a descrição das fórmulas presentes no AST de entrada sem eventos observados, variáveis ligadas, símbolos-raiz dos padrões e exemplos de termos da entrada. Isso não prova que uma fórmula nunca foi instanciada na busca original nem que esteja disponível no estado final do solver. As informações detalhadas de auditoria da seleção, omitidas destes exemplos abreviados, permanecem nos arquivos de coleta; não são uma nova classe de feedback neste desenho.

## O que cada comparação responde

| Comparação | Pergunta |
|---|---|
| 1 vs. 0 | O pacote base inline ajuda em relação ao mesmo prompt sem internals? |
| 2 vs. 1 | Seletor novo e métricas Scope, juntos, melhoram o pacote base? |
| 2 vs. 3 | Expor as fórmulas sem eventos e seus exemplos de termos acrescenta valor? |
| 4 vs. 2 | O fragmento SMT ajuda quando acrescentado ao pacote completo novo? |

O braço 2 muda **seleção e métricas simultaneamente**: essa comparação mede o conjunto, não separa as contribuições individuais. Isso é compatível com usar os experimentos anteriores para escolher o pacote combinado.

No braço 3, mantemos as estatísticas e contagens do inventário (inclusive quantas fórmulas sem eventos foram encontradas). Retiramos apenas o conteúdo das fórmulas e os exemplos de termos associados. Portanto, não é uma ablação de todo o complemento. Se a pergunta for remover qualquer informação sobre fórmulas sem eventos, seria outro desenho.

## Regras propostas para as duas sementes

- Mesmos 462 candidatos congelados, prompt comum, versão do modelo e avaliador; três propostas por tarefa/braço. No Solver Needs, cada braço já recebe seu feedback antes da primeira proposta; ela não é compartilhada.
- Duas sementes de geração, iguais entre braços dentro de cada repetição. Não tratar as 924 avaliações de cada braço como 924 problemas distintos.
- Mesmos artefatos salvos para montar os pacotes de cada candidato. Alterar a seleção não deve disparar um replay diferente só para esse braço. Reutilizar o pacote inicial também entre sementes evita misturar variação da geração com variação da coleta.
- NLA explícito e lei de catálogo verificada continuam permitidos; o formato de resposta permanece `mechanism`, `statements`, `law`, `nla`.
- Até 65.536 tokens no total, com 4.096 reservados para saída. Limites de conteúdo anteriores: base 24.576 e complemento 16.384, com os acréscimos sujeitos ao contexto global. Fórmulas Scope/instâncias continuam diagnósticos de replay, não a busca original do Verus.
- Os braços 2, 3 e 4 derivam da **mesma seleção de grupos e amostras**, antes do ajuste de contexto. Retirar um bloco não preenche o espaço liberado com novos quantificadores ou instâncias. Adicionar o fragmento não executa novamente o seletor.
- Cortes de contexto devem ser registrados por proposta, incluindo os grupos e amostras efetivamente expostos. Quando houver cortes diferentes nos braços 2/3/4, a comparação passa a incluir deslocamento de conteúdo. Para uma ablação estrita, pode-se ajustar uma única seleção comum que caiba no braço com fragmento e derivar os outros sem repor conteúdo; isso precisa ser escolhido ao implementar o runner.

Este diretório especifica os exemplos e as diferenças entre braços. **Não implementa a coleta, o ajuste conjunto de contexto, a execução das duas sementes ou os jobs Slurm dos cinco braços.** Não é necessário executar nada na infra para visualizar estes arquivos.
