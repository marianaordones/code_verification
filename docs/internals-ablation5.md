# Ablação dos cinco reparos selecionados

Este estudo usa Qwen2.5-Coder-14B-Instruct sem adapter, BF16, YaRN 2, contexto 61.440 e até 4.096 tokens de saída, com a mesma temperatura/top-p do experimento histórico. Uma A100 é solicitada para manter folga de memória e proximidade com a sessão histórica disponível. Nenhuma chamada de LLM foi executada na preparação local.

Três braços, cinco contextos e cinco sementes compartilhadas: **75 gerações independentes, uma proposta por geração**. Cada resposta é aplicada ao mesmo candidato congelado, nunca à resposta da semente anterior. O histórico anterior ao contexto congelado é o mesmo nos três braços.

| Braço | Informação |
|---|---|
| full | Pacote base24k+complement16k efetivamente enviado historicamente |
| remove_related | Mesmo pacote, sem grupos/fórmulas/termos associados à família de símbolos do reparo |
| instructions_only | Mesmo prompt de interpretação, código, histórico e diagnósticos, sem os blocos internos |

Os contextos são os pedidos históricos imediatamente anteriores ao reparo vencedor: proposta 1 para VB-20, VB-63 e V-210; proposta 2 para VB-34; proposta 3 para V-135. Isso é uma seleção retrospectiva de casos e contextos bem sucedidos, não uma avaliação representativa do benchmark. Nenhuma solução vencedora ou texto de orientação oracle é enviado. O conteúdo prévio já presente no candidato e histórico fica igual nos três braços.

Famílias retiradas, definidas com conhecimento retrospectivo da edição: `min_list` (VB-20), `candidate!f.?` (VB-63), `count_even` (V-135), `max_rcur` (VB-34) e `a_spec` (V-210). A remoção é por grupo/fórmula inteiro se qualquer campo contiver esses símbolos, incluindo bindings, literais e exemplos de termos. Os perfis do complemento são removidos/reindexados para não deixar referências erradas. Contadores globais da coleta permanecem, enquanto contadores de seleção obsoletos são omitidos. As fórmulas removidas e suas contagens ficam em `inputs/<ID>/removal.json`, não são enviadas ao LLM. A remoção pode ser mais ampla que um único trigger; não mede a importância isolada de um único token ou instância.

Todas as instruções de interpretação são idênticas. Acrescenta-se uma instrução comum de proposta única. A ordem dos ensaios é embaralhada deterministicamente; as sementes 20261019–20261023 são compartilhadas. Prompts menores são uma consequência da ablação: sem controle de comprimento, diferenças também podem refletir tamanho/atenção. Ausência de diferença em cinco sementes não prova irrelevância. full>remove_related e full>instructions_only, com edições semanticamente coerentes, seria evidência mais forte de contribuição dos trechos, ainda restrita a esses casos selecionados.

## Executar no cluster

Copie/atualize `internals_ablation/`, `data/solver-needs-ablation5/`, `tests/test_internals_ablation.py`, `scripts/slurm/internals_ablation5.slurm` e `scripts/submit_internals_ablation5.sh`. As entradas já foram construídas localmente a partir do ZIP dos 100; não é necessário transferir os ZIPs ou repetir a coleta.

Da raiz do repositório:

```bash
bash scripts/submit_internals_ablation5.sh smoke
```

Isso testa VB-63 com a primeira semente nos três braços. Depois:

```bash
bash scripts/submit_internals_ablation5.sh run
```

O smoke não é obrigatório: `run` executa todos os ensaios diretamente. Os três resultados do smoke são reutilizados. A configuração solicita `high_performance`, QoS `high`, uma GPU A100, 64 GiB de RAM e 12 horas; sem nodelist. Não atualize código/entradas durante o estudo. A retomada reutiliza respostas salvas. Não há novos replays ou captura de internals, apenas a verificação de cada nova resposta pelo Verus.

Saídas em `results/solver-needs-ablation5/comparison.md` e `comparison.json`, com sucessos por caso/braço/semente. Cada ensaio tem `request.json`, `response.json`, `action.json`, `candidate.rs`, `verification.json` quando aplicável e `result.json`. Rejeições do editor são separadas de falhas do Verus; falhas de infraestrutura não são finalizadas como insucesso. Os hashes dos binários Verus e Z3 são conferidos contra a execução histórica. Não há medição de novas estatísticas internas.

Para reconstruir as entradas localmente em outro diretório, usando o ZIP histórico: `python -m internals_ablation prepare --archive download_2026-11-30_17-58-54.zip --inputs OUT`. A seleção e o pacote enviados podem ser auditados sem carregar o modelo.
