# Solver Needs: seis braços de exposição de feedback

462 problemas congelados (os 100 iniciais + 362 restantes), Qwen2.5-Coder-14B-Instruct sem fine-tuning, três propostas por problema/braço/semente. As duas sementes padrão são **20261018 e 20261228**. Cada proposta usa `semente + número_da_proposta`, preservando a política anterior. A primeira proposta do Solver Needs não é compartilhada: os braços já recebem informações diferentes antes dela.

| Braço | Conteúdo |
|---|---|
| A0 | Sem internals; programa, diagnóstico e instruções convencionais. |
| A1 | Estatísticas unificadas e identificação/resultado de cada consulta. |
| A2 | A1 + fórmulas selecionadas, métricas por fórmula e alertas associados; sem amostras de instanciações. |
| A3 | A2 + até três amostras recuperadas por fórmula. |
| A4 | A3 + complemento completo: inventário, até 20 fórmulas sem eventos API observados e exemplos de termos. |
| A5 | A4 + fragmentos SMT, no **início** do bloco de internals. |

## Comportamentos e o antigo suspicious

Todos os quantificadores selecionados são mantidos, tenham alertas ou não. `detected_behaviours` aparece **somente se houver alertas associados** àquela fórmula; não se enviam listas vazias. Não é um filtro para expor apenas quantificadores problemáticos.

```json
"detected_behaviours": ["matching_loop", "possible_multiplicative"]
```

No Scope, `suspicious: false` identifica a categoria detectada pelo algoritmo, enquanto `true` corresponde a um alerta mais fraco/suspeito. Nenhum deles prova que o comportamento causou a falha de verificação. Não repetimos o booleano: `matching_loop`/`multiplicative` representam as detecções, e o prefixo `possible_` preserva as suspeitas. Se houver as duas intensidades do mesmo tipo para uma fórmula, mostramos apenas a mais forte. Os limiares são os da implementação Scope fixada, não uma definição universal.

Os alertas são associados às fórmulas, sem grafo ou listas de qids soltas. A associação usa fórmula exata ou correspondência estrutural única; qid sozinho não basta. Uma fórmula com eventos no trace, métricas e alerta pode não ter amostras recuperadas pelo callback. Ela continua elegível à seleção: em A3–A5 pode ter `instances: []`. Isso não significa zero eventos no Scope.

## Formato e seleção

Continua o formato compacto v2: uma contagem em `quantifier_metrics.observed_instantiation_events`; `statistics` reúne os seis contadores API e as métricas agregadas Scope. Não se repetem `scope`, `query_to_source_alignment`, `absence_meaning`, contagens API por fórmula ou totais de armazenamento. O prompt explica a proveniência e as limitações.

Selecionamos até **50 grupos no total por proposta**, não por consulta. A prioridade é a mesma família de heurística nova: fórmulas com comportamentos detectados, depois alternância entre relevância do candidato/operações e atividade (contagem/custo/multiplicatividade), com os demais grupos em seguida. A seleção de fórmulas aceita ausência de amostras; quando existem, usa primeiro uma e depois tenta a segunda e a terceira na ordem salva, sem fabricar substituições. Um grupo é consulta + fórmula.

A seleção do conteúdo principal mantém o limite de **24.576 tokens antes de acrescentar métricas/alertas**, e o complemento mantém **16.384 tokens**. Até três consultas com resultado original sat/unknown são consideradas. Métricas/alertas e fragmentos devem caber no contexto global; um fragmento tem até 4.096 tokens por consulta. O recorte é a última assertion ativa antes de check-sat, com prefixo/sufixo marcado quando necessário, e exige correspondência de hash da consulta. Não é a consulta inteira.

O A5 começa assim, antes das estatísticas:

```json
{
  "base": {
    "query_fragments": [
      {
        "query_id": "query-0003",
        "query_sha256": "...",
        "selection": "last_active_assertion_before_check_sat",
        "complete": true,
        "smt": "(assert (not ...))"
      }
    ],
    "captured_failing_queries": 1,
    "query_limit": 3,
    "queries": []
  },
  "complement": null
}
```

O trecho acima é apenas um esquema abreviado. Em A5 real, `queries` contém estatísticas/fórmulas e o complemento é incluído quando disponível.

## O que permanece fixo

- Mesmo system prompt em todos os braços, inclusive A0, sem rótulos do braço no conteúdo fornecido ao LLM.
- Mesmo programa inicial, diagnóstico congelado, catálogo e política de aceitação. Resposta de um slot/settings: `mechanism`, `statements`, `law`, `nla`. NLA explícito e leis verificadas são permitidos. Não é o editor multi-edit.
- Até **65.536 tokens totais**, **4.096 reservados para saída**, YaRN fator 2 e utilização padrão de 95% da VRAM; uma GPU por job.
- Um superset selecionado é construído para cada candidato. A2–A5 derivam dele, sem nova seleção ou reposição do espaço liberado. A3/A4 têm a mesma base antes de cortes; A5 acrescenta somente os fragmentos.
- Os inputs da primeira proposta são compartilhados entre as duas sementes. A preparação lê consultas, eventos e inventários salvos; **não chama Verus, Z3 ou LLM**.

Esta execução adota uma base canônica única dos artefatos Scope salvos: estatísticas/amostras/inventário vêm dos respectivos replays desse conjunto. Não mistura o complemento histórico de outro replay para preencher o pacote. Assim, ela não promete reproduzir byte a byte os pacotes do experimento anterior de 153/154 sucessos. A0 é o controle desta nova execução.

Nas propostas seguintes, os candidatos podem divergir, então não se afirma que o feedback continue idêntico entre braços ou sementes. A0 não executa replay diagnóstico; A1–A5 usam a mesma rotina de coleta completa e ocultam os blocos que não pertencem ao braço. Portanto, é uma **ablação de exposição**, não uma comparação do menor custo possível de coleta de cada conteúdo. A seleção pode usar métricas/eventos que não são expostos em A1 ou A2.

## Contexto e disponibilidade

Antes de cada inferência, os internals são reduzidos de forma estruturada se necessário. Programa, diagnóstico, instruções, catálogo e histórico não são cortados. Remove-se primeiro instâncias extras, exemplos de termos, fórmulas sem eventos, grupos do fim da seleção e, por último, fragmentos/metadados. As diferenças após cortes ficam auditadas; não confundir uma ablação nominal com conteúdos efetivamente iguais depois de cortes diferentes.

Se nem o prompt convencional couber, registra `context_without_internals_too_large`, não chama o modelo naquele caso e segue os demais problemas. Falta de VRAM ao inicializar o vLLM ou erro real de infraestrutura continuam sendo erros do job; esse tratamento de contexto não os mascara.

Dados ausentes são `null` ou blocos ausentes, nunca contagens zero inventadas. O contador API de instanciações não substitui um contador Scope ausente. Se o trace falhar mas o replay API estiver válido, estatísticas/amostras API podem permanecer com métricas Scope `null`. Eventos Scope com associação ambígua não ganham amostras atribuídas por qid. O inventário incompleto é sinalizado.

## Como submeter

Atualize o repositório antes de submeter e preserve o checkout durante a execução. Arquivos novos:

- `feedback_ladder/`, incluindo `prompts/system.txt`;
- `scripts/submit_feedback_ladder.sh`;
- `scripts/slurm/feedback_ladder_prepare.slurm`;
- `scripts/slurm/feedback_ladder_run.slurm`;
- `scripts/slurm/feedback_ladder_report.slurm`;
- `scripts/check_feedback_ladder.py` (checagem local opcional).

Dependências reutilizadas já existentes: `feedback_diagnostics/`, `packet_components/assets.py`, `scope_ablation/`, os módulos de verificação e os scripts de runtime/nativos. Não é necessário alterar resultados antigos.

```bash
bash scripts/submit_feedback_ladder.sh --gpu L40S --qos high
```

Padrões: referência `results/solver-needs-scope-ablation462`, saída nova `results/solver-needs-feedback-ladder462`. O script submete uma preparação CPU, **12 jobs GPU** (seis braços × duas sementes) dependentes dela, e um relatório após esses jobs. Isso não garante 12 GPUs executando simultaneamente: os limites da conta/QoS e a disponibilidade continuam valendo. Memória padrão: 32G na preparação, 64G por job GPU. Pode usar `EVAL_RAM=42G` se apropriado ao runtime; a RAM solicitada não aumenta a VRAM.

Para uma referência ZIP ou outro local:

```bash
bash scripts/submit_feedback_ladder.sh \
  --reference download_2026-12-23_17-10-26.zip \
  --output results/solver-needs-feedback-ladder462 \
  --gpu L40S --qos high
```

Para escolher sementes:

```bash
bash scripts/submit_feedback_ladder.sh --seeds 20261018 20261228 --gpu L40S --qos low
```

Para submeter somente parte dos braços, sem alterar a preparação dos seis:

```bash
bash scripts/submit_feedback_ladder.sh --arms A0 A4 --gpu L40S --qos high
```

Para retomar um braço/semente interrompido, sem repetir preparação ou tarefas concluídas:

```bash
bash scripts/submit_feedback_ladder.sh --stage run --arm A3 --seeds 20261018 --gpu L40S --qos high
```

Para refazer apenas o relatório, sem solver/inferência:

```bash
bash scripts/submit_feedback_ladder.sh --stage report --qos low
```

## Prompt e auditoria

O prompt novo está em `feedback_ladder/prompts/system.txt`. Preserva as instruções de tarefa, preservação e gramática do prompt recente; atualiza apenas o trecho de internals para comportamentos e fragmentos opcionais. Não pede explicação ou raciocínio do modelo.

Resultados por `seed-SEMENTE/A0...A5/ID/attempt_01/`:

- `request.json`: prompt exato e semente efetiva;
- `exposure.json`: pacote efetivamente apresentado e auditoria de coleta/seleção;
- `context-budget.json`: tokens e contagens antes/depois, itens removidos;
- `response.json`, `action.json`, `candidate.rs`, `verification.json`, `result.json`.

`inputs/full/ID.json` preserva o superset inicial. `inputs/prepared/ID.json` traz disponibilidade, alertas, amostras ausentes e tamanhos iniciais. `comparison.json`/`comparison.md` separam sementes e braços; as sementes repetem os mesmos 462 problemas, não criam 924 tarefas independentes. Os relatórios incluem acertos por categoria, erros, chamadas, custos, cortes e quantidades efetivamente expostas.

Checagem offline em três casos reais, sem GPU ou solver:

```bash
python scripts/check_feedback_ladder.py --reference download_2026-12-23_17-10-26.zip
```

Testes: `python -m unittest tests.test_feedback_ladder -v`. A capacidade de VRAM e a inferência precisam ser verificadas na infra; o teste local não carrega o modelo.

## Acrescentar uma terceira semente sem refazer a coleta inicial

```bash
bash scripts/submit_feedback_ladder_seed.sh --gpu L40S --qos high --seed 20270115
```

O launcher copia os inputs de `results/solver-needs-feedback-ladder462` para `results/solver-needs-feedback-ladder462-seed20270115`, submete seis jobs GPU e um relatório final. Não altera a pasta original. Casos, prompt, pacotes iniciais e auditorias ficam idênticos byte a byte; apenas a lista de sementes e a proveniência da cópia mudam. Continuam três propostas, contexto de 65.536 e reserva de saída de 4.096 tokens, mesmas ações e critérios de aceitação. Após a primeira proposta, a coleta continua conforme o candidato de cada braço.

É possível escolher `--source DIR`, `--output NOVO_DIR`, `--seed INTEIRO`, `--gpu L40S|A100` e `--qos high|low`. A cópia valida os hashes congelados e a implementação atual; se acusar mudança de código, use o checkout correspondente à execução original, sem apagar a validação ou modificar seu manifesto. As novas ferramentas de cópia/análise ficam fora dos módulos cujos hashes identificam o experimento.

Para retomar somente um braço dessa terceira semente:

```bash
bash scripts/submit_feedback_ladder.sh --stage run --output results/solver-needs-feedback-ladder462-seed20270115 --seeds 20270115 --arm A3 --gpu L40S --qos high
```

## Análise offline dos resultados e das hipóteses de mecanismo

```bash
bash scripts/submit_feedback_ladder_analysis.sh --qos low --studies results/solver-needs-feedback-ladder462 results/solver-needs-feedback-ladder462-seed20270115 --output analysis/feedback-ladder
```

Este job usa somente CPU na `high_performance`, com 8G de RAM e bibliotecas padrão do Python. Não chama LLM, Verus ou Z3, nem exige que os hashes do código atual coincidam com a execução passada. Compara os metadados de configuração/inputs entre estudos e sinaliza diferenças. Pastas inexistentes e tarefas pendentes são registradas; pares incompletos são comparados somente nas tarefas concluídas em ambos. Médias usam execuções completas. O código falha, em vez de agregar, se encontrar resultados conflitantes para a mesma semente/braço.

Gera `report.md`, `analysis.json` e, com respostas individuais disponíveis, `attempts.csv`. Inclui curvas e incrementos por proposta, médias e amplitude entre sementes, categorias, NLA versus demais categorias, erros normalizados pelo número de chamadas, custos registrados, quantidades expostas, exclusivos e Jaccard. Testes exatos de McNemar são exploratórios, por semente, sem ajuste para comparações múltiplas. Tempos registrados não incluem necessariamente preparação e carregamento do modelo; não equivalem ao tempo total do Slurm.

O prompt exige `mechanism` em **todas** as propostas. A análise usa o texto original em `attempt_01/response.json`, inclusive quando a edição foi recusada. Não usa `action.json`, que pode conter uma ação herdada. Apresenta concordância por categoria, matriz de confusão, distribuição de rótulos, macro recall e previsões explícitas de `nla: true`, distinguindo-as das configurações efetivamente aceitas. A primeira proposta é a comparação principal; as seguintes são condicionadas às falhas anteriores. O rótulo do artigo descreve probes, e não necessariamente a causa única nem a estratégia usada no reparo.

Também pode ler apenas um `comparison.json`:

```bash
python scripts/analyze_feedback_ladder.py --comparisons CAMINHO/comparison.json --output analysis/feedback-ladder
```

Nesse modo, a concordância de mecanismos fica indisponível, pois os resumos não guardam as respostas. Os erros do verificador e as rejeições de edição se sobrepõem; não devem ser somados. Um resultado `null` do verificador não garante que a edição foi aceita.
