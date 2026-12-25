# Quatro diagnósticos do pacote antigo

462 problemas congelados do Solver Needs, Qwen2.5-Coder-14B-Instruct sem adapter, três propostas por problema. Não há um novo braço sem alterações: as comparações com o pacote antigo já executado são históricas.

| Braço | Alteração |
|---|---|
| `new_selector` | Formato antigo, mas prioriza comportamentos Scope; depois alterna relevância do código e atividade (contagem/custo/multiplicatividade). Até 50 grupos e três instâncias, base de 24.576 tokens. |
| `query_fragment` | Pacote antigo mais a última assertion ativa antes do check-sat, até 4.096 tokens por consulta. |
| `inline_counts` | Move a contagem exata de eventos do perfil separado para a fórmula correspondente. Mantém as fórmulas sem eventos e as instâncias. |
| `scope_metrics` | Pacote antigo mais totais Scope por consulta e contagem/custo/multiplicatividade por fórmula. Mantém seleção e amostras antigas. |

O pacote antigo inclui Base24k + complement16k. Antes do ajuste ao contexto, os três braços aditivos preservam suas fórmulas e instâncias; nenhum deles usa um novo seletor de instâncias. O seletor novo prefere as instâncias antigas quando encontra correspondência estrutural única. Para fórmulas novas, usa os eventos já salvos no replay de referência da mesma consulta. Isso não garante buscas idênticas. Os perfis do complemento são reindexados; suas fórmulas sem eventos permanecem intactas. Esses metadados reindexados podem mudar o tamanho do complemento.

Todos recebem exatamente o mesmo prompt explicativo, incluindo a descrição dos campos opcionais, e o mesmo método de aceitação: JSON `mechanism`, `statements`, `law`, `nla`; um slot, lei de catálogo verificada opcional e ativação explícita de NLA permitida. Não é solicitada explicação do reparo. Sementes e parâmetros de amostragem vêm dos inputs congelados anteriores.

## Contexto

Padrão atual: 65.536 tokens totais e reserva de 4.096 para saída. Preparações novas usam YaRN fator 2 sobre 32.768 posições. Na adaptação de uma preparação anterior, o fator YaRN original é preservado para não introduzir outra mudança no modelo. É um aumento da extensão posicional também, comum aos quatro braços. A comparação com execuções antigas não isola esse efeito. A preparação mede os prompts com o tokenizer fixado. Antes de cada chamada, entrada + 4.096 de saída são conferidos; quando necessário, corta apenas internals estruturados, registrando os cortes. Não corta programa, diagnósticos, instruções, catálogo ou histórico. Se nem o prompt convencional couber, registra o caso como indisponível por contexto e continua os outros problemas, sem chamar o modelo naquele caso. Não promete suporte de memória em uma L40S: a capacidade do KV cache é verificada pelo vLLM ao iniciar. A100 é o padrão do script; o teste local não carrega o modelo.

O fragmento é apenas um recorte textual, possivelmente prefixo/sufixo com omissão explícita, não uma consulta executável nem uma correspondência precisa com a linha da falha. A associação exige SHA-256 idêntico, nunca somente o ID. Entre as consultas antigas, duas não estavam nos inputs de referência auditados; o código tenta o arquivo histórico original, conferindo o hash. Se não existir, registra ausência. Métricas ausentes ou ambiguamente associadas são `null`, não zero. Contagens API e métricas Scope pertencem a replays distintos e são identificadas separadamente.

## Submissão

Atualize `packet_components/`, `scripts/submit_packet_components.sh`, `scripts/slurm/packet_components_*.slurm`, `scripts/check_packet_components.py` e suas dependências já usadas em `feedback_diagnostics/` e `scope_ablation/`. Preserve os resultados anteriores.

```bash
bash scripts/submit_packet_components.sh --gpu A100 --qos low
```

Isso submete preparação CPU e quatro jobs GPU dependentes dela, um por braço, e um relatório final. Padrões: `results/solver-needs-scope-ablation462` como referência, `data/solver-needs-feedback-controls462` como fonte antiga, resultado novo em `results/solver-needs-packet-components462`. A referência também pode ser um ZIP com `inputs/manifest.json`.

```bash
bash scripts/submit_packet_components.sh --gpu L40S --qos high
```

Não troque configuração/checkout durante a execução. Para retomar um braço interrompido, use a mesma configuração, diretório e versão do código:

```bash
bash scripts/submit_packet_components.sh --stage run --arm query_fragment --gpu A100 --qos high
```

Um contexto menor só deve ser usado se todos os prompts couberem. Use outro output para mudar o contexto:

```bash
bash scripts/submit_packet_components.sh --context 65536 --gpu L40S --qos low --output results/solver-needs-packet-components462-64k
```

Preparação não roda Verus, Z3, replay ou inferência. Nos reparos seguintes, o candidato muda: o pacote antigo é coletado normalmente; seletor novo e métricas Scope requerem também o replay instrumentado. Os outros dois braços não inicializam o exporter Scope. Fórmulas são associadas por fingerprints lineares com compartilhamento de lets; não se expande a DAG. A contagem intermediária de tokens usa cache, e cada prompt final é conferido pelo tokenizer nativo.

## Inspeção

`inputs/prepared/ID.json` contém tamanhos e cobertura por braço. `ARM/ID/attempt_01/request.json` mostra o prompt exato; `exposure.json` contém o pacote e auditoria. `comparison.json` e `comparison.md` agregam acertos, categorias, erros e custos. Os dados originais não são alterados.

O teste de amostra abaixo lê apenas dados salvos e o tokenizer, sem GPU:

```bash
python scripts/check_packet_components.py --reference download_2026-12-23_17-10-26.zip
```


## Reaproveitar a preparação anterior na L40S (64k)

A adaptação é destinada à execução que falhou ao inicializar o vLLM, antes de produzir qualquer request do modelo. Confere hashes e copia apenas inputs imutáveis para um diretório novo, sem Verus, replay, seleção ou nova tokenização. Preserva byte a byte os arquivos dos pacotes iniciais dos quatro braços; o pacote efetivamente enviado pode ser reduzido para caber no contexto. Modifica o limite do engine para 65.536 e permite utilizar 95% da memória da GPU. Não altera os 4.096 tokens de saída, a política de aceitação, o YaRN original nem as sementes.

```bash
bash scripts/submit_packet_components.sh \
  --reuse-inputs results/solver-needs-packet-components462 \
  --output results/solver-needs-packet-components462-64k-l40s \
  --context 65536 \
  --gpu-memory-utilization 0.95 \
  --gpu L40S --qos high
```

Submete um job CPU curto de adaptação e quatro jobs L40S dependentes dele. Possíveis excessos são registrados e não bloqueiam a adaptação. Antes de cada inferência, o pacote é ajustado à entrada disponível, reservando 4.096 tokens de saída. A redução remove instâncias extras (terceira, depois segunda), exemplos de termos, fórmulas sem eventos do fim da lista, grupos do fim da seleção, fragmentos/metadados e, se necessário, todo o feedback. Nunca corta uma fórmula SMT ou um JSON ao meio. Os perfis são atualizados para os grupos/instâncias que permaneceram. O mesmo procedimento é usado nas propostas posteriores.

A adaptação não certifica capacidade de VRAM, que será conferida pelo vLLM. Com o perfil observado no log anterior, 64k requer aproximadamente 12 GiB de KV cache, contra 15 GiB em 80k; a utilização de 95% deve aumentar a memória disponível em relação aos 90% anteriores, mas isso depende da GPU e dos processos no nó.

Atualize `packet_components/`, `scripts/submit_packet_components.sh` e `scripts/slurm/packet_components_adapt.slurm`. Não atualize o checkout de jobs antigos enquanto estiverem executando. Jobs antigos ainda pendentes devem ser cancelados antes da mudança, pois sua identidade de código deixará de corresponder.


### Auditoria de cortes

Cada tentativa grava `context-budget.json`: tokens antes/depois, quantificadores/instâncias/fórmulas antes/depois, operações removidas e se o pedido coube. `exposure.json` e `request.json` mostram apenas o conteúdo efetivamente enviado. `comparison.json` informa `internals_trimmed_attempts`, `context_unserviceable_tasks` e `model_calls`. Um caso sem espaço nem para o prompt convencional é registrado com `context_without_internals_too_large`; a execução dos outros casos continua. Essa limitação não deve ser interpretada como incapacidade de provar do modelo.

Como os cortes podem diferir entre braços, considere a exposição efetiva na análise. O pacote completo original permanece nos inputs. Não reutilize um diretório iniciado com a política anterior: use, por exemplo, `results/solver-needs-packet-components462-64k-trim-l40s` como output novo, mantendo `--reuse-inputs results/solver-needs-packet-components462`.
