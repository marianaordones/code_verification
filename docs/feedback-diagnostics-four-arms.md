# Quatro diagnósticos de prompt, pacote e seleção

Todos usam os mesmos 462 candidatos/slots, diagnósticos iniciais e contextos-fonte
do experimento SMT Scope concluído. Não há adapter. O modelo, revisão, seed,
sampling, YaRN, editor, parser, catálogo e verificador são preservados.

| Braço | Prompt de sistema | Feedback |
|---|---|---|
| A_old_prompt_none | Antigo congelado | Nenhum |
| B_old_prompt_old_packet | Antigo congelado | Pacote antigo 24k + 16k |
| C_new_prompt_old_packet | Novo congelado | O mesmo pacote antigo inicial de B |
| D_new_prompt_old_selector | Novo congelado | Núcleo novo com universo API e seleção antigos, sem complemento |

Três propostas por tarefa e braço. O texto antigo que diz FOUR é preservado
literalmente para a réplica do prompt; o executor faz três propostas. O prompt
novo mantém THREE. Nenhuma outra instrução é acrescentada a um dos prompts.
As respostas são as quatro chaves `mechanism`, `statements`, `law` e `nla`.
Não há geração de arquivo completo nem interface multi-edit. NLA explícito e
leis verificadas continuam permitidos em todos os braços.

## Fontes e preparação

Origens padrão:

* `results/solver-needs-scope-ablation462/inputs`: candidatos, diagnósticos,
  prompt novo, eventos API e métricas SMT Scope já coletados.
* `data/solver-needs-feedback-controls462`: prompt antigo e pacotes antigos
  iniciais congelados. Não se usa o campo herdado `config.system_prompt_text`
  para adivinhar qual prompt foi enviado.

A preparação é CPU e **não executa Verus, Z3, replay ou inferência**. Confere hashes,
igualdade dos programas/slots/templates e o vínculo entre os manifests. B/C
recebem exatamente o mesmo objeto de pacote antigo na primeira proposta. Os
casos antigos sem pacote continuam presentes, com feedback ausente registrado.
Todos os novos braços usam os diagnósticos iniciais da referência atual;
reproduz-se o texto/política do prompt antigo, não cada byte dos diagnósticos
históricos. Nenhuma resposta histórica é contada como sucesso novo.

O leitor aceita o diretório do estudo, seu `inputs/`, ou o ZIP com raiz `inputs/`.
Não extrai o tráfego inteiro nem copia os 2 GB de traces para cada job. A leitura
do ZIP é sincronizada e confere hashes dos arquivos usados. Os inputs preparados
de saída são independentes dessas origens durante a avaliação.

Os limites continuam em **61.440 tokens totais, reservando 4.096 para saída**.
B/C mantêm cotas de **24.576** para o pacote base e **16.384** para o complemento.
O pacote inicial antigo nunca é reduzido silenciosamente: se não couber em algum
dos dois prompts, a preparação falha antes da inferência. No refresh, o seletor
antigo usa o mais restritivo dos dois prompts para o mesmo candidato.

D conserva o orçamento global do núcleo novo, fragmentos até 4.096 tokens por
consulta, métricas e comportamentos. Lê os eventos API das mesmas consultas
concordantes da coleta atual e aplica prioridade por identificadores/relevância,
até dois grupos de representação e dois de outros axiomas de fundo por pacote,
até 50 grupos, preenchendo eventos em rodadas até três por grupo. O universo API
não é limitado às fórmulas ativas do trace, mas as consultas precisam estar
disponíveis na coleta nova. Métricas só são ligadas por correspondência estrutural
inequívoca; caso contrário são `null`. Não há complemento nesse braço, pois a
comparação de referência é o `instances` já concluído, de 108 sucessos.

Após cada falha, o candidato pode divergir entre braços. B/C reaplicam o coletor
e o seletor antigos ao seu próprio candidato; D coleta os novos dados e reaplica
a seleção antiga. Não se usa feedback referente ao candidato de outro braço.

## Enviar os quatro jobs

Na raiz do repositório na infra:

```bash
bash scripts/submit_feedback_diagnostics.sh --gpu L40S --qos low
```

Ou, escolhendo A100 e high:

```bash
bash scripts/submit_feedback_diagnostics.sh --gpu A100 --qos high
```

Uma preparação CPU é seguida por quatro jobs independentes, cada um com uma GPU,
na `high_performance`, e um relatório após os quatro. Slurm pode enfileirar parte
deles conforme recursos/limites de QoS. Defaults: 32G e 12h para preparação; 64G
e dois dias para avaliação. Ajuste com `PREP_RAM`, `PREP_TIME`, `EVAL_RAM` e
`EVAL_TIME`. Nenhum nó específico é fixado.

Para apontar outra referência, inclusive o ZIP:

```bash
bash scripts/submit_feedback_diagnostics.sh --gpu L40S --qos low \
  --reference download_2026-12-23_17-10-26.zip \
  --old-source data/solver-needs-feedback-controls462 \
  --output results/solver-needs-feedback-diagnostics462
```

Para preparar primeiro:

```bash
bash scripts/submit_feedback_diagnostics.sh --stage prepare --qos low
# Após a conclusão da preparação:
bash scripts/submit_feedback_diagnostics.sh --stage run --gpu L40S --qos low
```

Para retomar apenas B, preservando o mesmo diretório:

```bash
bash scripts/submit_feedback_diagnostics.sh --stage run \
  --arm B_old_prompt_old_packet --gpu A100 --qos high
```

Para relatar resultados parciais:

```bash
bash scripts/submit_feedback_diagnostics.sh --stage report --qos low
```

Saída padrão: `results/solver-needs-feedback-diagnostics462/`.
Em `inputs/packets/ID.json`, a chave `old` é compartilhada por B/C e
`new_old_selector` contém D. `inputs/cases/ID.json` guarda `old_system` e `system`
com os textos exatos. Cada tentativa salva `request.json`, `exposure.json`,
`response.json`, `action.json`, `candidate.rs`, `verification.json` e `result.json`.
O resumo fica em `comparison.md/json`; os IDs dos jobs ficam em
`logs/feedback-diagnostics-submission-*.tsv`.

## Garantias e interpretação

* B versus A: pacote antigo sob prompt antigo.
* C versus B: mudança do prompt, com pacote inicial idêntico.
* C versus controle novo já concluído: pacote antigo sob prompt novo, comparação
  entre execuções, não um controle contemporâneo adicional.
* D versus `instances` já concluído: núcleo novo com seleção antiga versus nova,
  também uma comparação entre execuções. Não isola o efeito de reservar espaço
  para o complemento; esse teste deve ser separado.

A preparação usa cache de contagem por linhas/peças do pretokenizador BPE e preserva a
normalização NFC. A associação de fórmulas usa hashes estruturais sem expandir
`let` compartilhados em árvores potencialmente enormes. Confere as primeiras contagens contra o tokenizer original e
confere novamente, pelo caminho original, **todos os quatro prompts finais** de
cada tarefa antes de salvar. Durante a avaliação, a contagem é a do tokenizer do
próprio vLLM. Não se estima o contexto por número de caracteres.

Não atualize estes módulos durante uma execução. A retomada valida os hashes;
mudanças de protocolo exigem outro diretório de saída. Os scripts antigos não
foram alterados, preservando a possibilidade de relatar os estudos concluídos.

## Validação realizada

Dez testes passaram no WSL, incluindo igualdade B/C, ausência de feedback em A,
retomada, ativação de NLA, limites do seletor antigo, hashes de arquivos e contagem
otimizada versus original em centenas de textos. Três casos reais (`V-245`,
`V-135`, `V-411`) tiveram os quatro prompts montados e conferidos pelo tokenizer
original, sem ultrapassar entrada + reserva. Relatório:
`analysis/feedback-diagnostics-smoke/report.json`. Os scripts passaram por
`bash -n`. A preparação completa dos 462 e a inferência ficam para a infra;
nenhum resultado de modelo foi produzido nesta validação local.
