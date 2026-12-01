# Reaproveitar os 100 preparados: Qwen14B, somente G

O experimento novo é independente de `results/smt-scope-qwen30b-100`, que é lido e nunca alterado. Usa Qwen/Qwen2.5-Coder-14B-Instruct, revisão aedcc2d42b622764e023cf882b6652e646b95671, BF16, YaRN fator 2, contexto 65.536, saída 4.096, três propostas, mesmas sementes/IDs/instruções. Executa apenas G: base24k 50×3, complemento16k e X/Y até 8k/4k. Nenhum controle contemporâneo; comparações com resultados antigos são entre execuções e também mudam apresentação/prompt.

## Submissão

Atualize `scope14_study/`, `scripts/slurm/smt_scope_qwen14b_g.slurm`, `scripts/submit_smt_scope_qwen14b_g.sh` e `tests/test_scope14_study.py`. Os módulos históricos `scope_study`, `solver_needs_study`, runtime e exportador já existentes são reutilizados, sem modificá-los.

Da raiz do repositório no cluster:

```bash
bash scripts/submit_smt_scope_qwen14b_g.sh all
```

Isso migra a preparação existente e executa os 100 IDs. Não é preciso rodar novamente `submit_smt_scope_study.sh prepare`. Para origem ou destino diferentes:

```bash
bash scripts/submit_smt_scope_qwen14b_g.sh all \
  results/smt-scope-qwen30b-100 \
  results/smt-scope-qwen14b-G-100
```

Smoke opcional de um caso: substituir `all` por `smoke`. Para retomar: substituir por `run`, mantendo o destino. É solicitado um único A100, high_performance/high, até 48 horas, sem nodelist. Uma A100 com memória adequada evita tanto o problema de comunicação de duas GPUs quanto a pressão de KV cache da L40S em 64k. `SCOPE_GPU_TYPE=L40S` permite testar uma L40S, sem garantia de memória suficiente. Não altere código durante a execução.

## O que é reutilizado

O comando lê e confere hashes de somente quatro arquivos congelados por caso: task, candidate, verification e scope-feedback. Copia os metadados/candidato e pacotes selecionados, sem duplicar todos os traces ou executar Verus/Z3/SMT Scope. Não exige que a implementação atual coincida com o fingerprint antigo, mas confere a integridade dos arquivos de origem e registra a origem e seu manifesto. O novo estudo tem seu próprio fingerprint.

Reconta os tokens com o tokenizer 14B, mantém o conteúdo C exato e, se necessário, retira apenas bundles finais X/Y para respeitar seus limites e o espaço total. Alterações são registradas em `inputs/<ID>/migration-audit.json`; se C sozinho não couber, interrompe em vez de truncar. Isso ainda demanda leitura/tokenização, mas não repete a coleta que levou horas. A cobertura e quantidade de pacotes alterados ficam no manifest. Os limites de tokens das seleções originais de C referem-se ao tokenizer anterior; a verificação decisiva agora é a do prompt inteiro com o tokenizer 14B.

Após uma nova resposta falha, a proposta seguinte precisa de feedback correspondente ao NOVO candidato. Nesses casos, são executados novos Verus/captura/replays: não se apresenta o trace antigo como busca do candidato alterado. No máximo duas reconstruções por tarefa. Toda resposta concluída e feedback concluído são armazenados para retomada.

## Otimizações

- Grafo indexado por nó e instâncias por quantificador; evita varrer todos os nós/arestas para cada quantificador.
- Bundles de prova produzidos sob demanda, sem materializar toda a lista antes de selecionar.
- Cada bundle excessivo é descartado antes de retokenizar o pacote acumulado. Novo limite explícito de 256 KiB por candidato serializado para evitar intermediários com milhões de tokens; omissões são registradas. Esse limite só se aplica a pacotes de reparos novos, não aos pacotes iniciais reutilizados.
- Nenhuma coleta/compilação por caso na migração; o exportador usa o cache existente do cluster.
- Respostas rejeitadas/sem alteração byte a byte e com a mesma opção NLA reutilizam a verificação e os eventos do candidato idêntico; a rejeição aparece no histórico. Essa reutilização é registrada e não é apresentada como nova busca do solver.
- Modelo carrega uma vez, em uma GPU. Os pesos 14B previamente baixados usam o cache existente.
- Relatório atualizado após CADA proposta, incluindo tentativas salvas mesmo antes de concluir a tarefa; logs anunciam carregamento, geração, verificação e coleta seguinte.

As otimizações não garantem uma duração específica: novas coletas após falhas ainda podem ser caras. A seleção de novos pacotes tem uma proteção adicional de tamanho; não se deve afirmar identidade total de seleção com o algoritmo antigo em registros gigantes.

Resultados: `results/smt-scope-qwen14b-G-100/comparison.md` e `.json`. Prompts reais em `G/<ID>/attempt_XX/request.json`; feedback inicial em `inputs/<ID>/scope-feedback.json`; feedback para a próxima proposta em `G/<ID>/attempt_XX/scope-feedback.json`. Não somar os resultados desse único braço com controles antigos como se fossem um ensaio pareado contemporâneo.
