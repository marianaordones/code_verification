# Piloto local: métricas do SMT Scope

Resultados: [relatório](../analysis/smt-scope-metrics-pilot/report.md),
[dados completos](../analysis/smt-scope-metrics-pilot/report.json),
[validação](../analysis/smt-scope-metrics-pilot/validation.json),
[exemplo compacto real](../analysis/smt-scope-metrics-pilot/example-metrics.json).

## O que foi executado

Z3 4.12.5 no WSL e biblioteca Rust original do SMT Scope, commit
`665f9263c6102ff63494dafb39976d015c675951`. Os cinco arquivos centrais de
métricas/algoritmos foram comparados com o conteúdo desse commit, normalizando
apenas finais de linha; todos coincidiram. O extrator usa a API pública da
biblioteca; não estima matching loops ou custos por heurísticas próprias.

Cinco entradas: dois controles pequenos, o exemplo `running_example.smt2` do
próprio SMT Scope e duas consultas reais salvas do Verus (65.459 e 242.238 bytes).
Cada entrada foi executada duas vezes em três condições: normal, `proof=true`,
e `proof=true trace=true`. O timeout do solver foi 2 segundos em todas elas;
nenhuma atingiu esse limite. Cada trace foi exportado com e sem detecção de loops.
Não houve chamada ao Verus nem inferência de LLM.

As 10 comparações preservaram `sat`/`unsat`/`unknown` entre as três condições;
isso não demonstra identidade da busca, nem concordância com uma execução
histórica do Verus. As 20 extrações terminaram normalmente, com contagens
consistentes e referências dos comportamentos resolvidas.

## Campos disponíveis e significado

* `aggregate.ematching_quantifier_events`: eventos classificados como
  instanciações de quantificadores por E-matching.
* `aggregate.instantiations`: categoria mais ampla da API, incluindo eventos de
  resolução de teoria, MBQI e axiomas internos. Não deve receber o mesmo rótulo
  do contador anterior. No exemplo do artigo são 381 eventos de quantificadores
  e 848 eventos no total, dos quais 467 são de teoria.
* `ground_terms_enodes`: total de e-nodes do trace, não quantidade de termos
  textuais distintos na consulta original.
* `given_equalities_nontrivial` e `transitive_equalities`: correspondem aos
  totais apresentados como proved/used equalities na interface atual.
* `proof_steps`, `nontrivial_non_quantifier_proof_steps`, `cdcl_tree_nodes`:
  contagens das respectivas estruturas observadas; não são tempos.
* `problem_behaviours`: tipo, detalhe, marca de suspeita e IDs das fórmulas
  envolvidas. Os IDs são resolvidos na tabela `quantifiers`, que contém `qid` e
  fórmula. Lista vazia significa ausência de detecção neste trace, não ausência
  demonstrada de problemas.
* `observed_instantiation_events`: contagem por quantificador, preservando a
  identidade interna da fórmula no trace.
* `average_cost`: soma dos custos estruturais atribuídos às instanciações do
  quantificador dividida por sua contagem. O grafo de dependências é construído
  internamente para obter esse custo; não precisa ser enviado ao modelo. Não é
  duração em segundos. Para zero instanciações, o piloto usa `null`.
* `multiplicativity_by_pattern`: a API calcula multiplicatividade por padrão,
  como instâncias únicas divididas pelos inputs de matching distintos contados
  pelo algoritmo. O valor bruto zero quando não há inputs contados deve ser
  interpretado como não informativo; o algoritmo omite essa contagem em padrões
  simples. Não significa que o quantificador nunca gere termos. Se o pacote
  futuro usar um único número por quantificador, uma política possível é o
  máximo dos padrões informativos, com `null` quando nenhum for informativo.

No exemplo do artigo foram recuperados `add-lt` com 361 instanciações, custo
médio 1 e multiplicatividade 19, e `pop-trim` com 20 instanciações e custo médio
29,04. O algoritmo detectou matching loop em `pop-trim` e comportamento
multiplicativo em `add-lt`. A multiplicatividade bruta de `pop-trim` é zero nesta
versão, pela convenção acima. Os limiares do código fixado são >=2 para alerta
suspeito e >=4 para alerta multiplicativo confirmado; não foi imposto o limiar
5 descrito em outras apresentações da ferramenta.

## Tempo e otimizações

Consulte as medições brutas no relatório. Na execução final, gerar o trace e
analisá-lo levou aproximadamente 0,16 s e 0,51 s nas duas consultas reais. A
análise isolada levou aproximadamente 0,07 s e 0,22 s. São médias de duas
repetições em um notebook, não uma garantia para o dataset inteiro.

O extrator foi compilado em release e usa armazenamento nativo do WSL para os
traces e cache de compilação. Não inicializa GUI, não serializa grafos e evita
construir mapas de dependência por quantificador desnecessários para essas
métricas: soma diretamente os custos já calculados pelo mesmo algoritmo do
SMT Scope. O formatador limita a expansão de fórmulas a profundidade 12 e 4096
bytes, evitando expandir ilimitadamente DAGs compartilhados. Seis fórmulas na
maior consulta atingiram o limite de bytes, explicitamente registrado.

O piloto limita cada trace a 128 MiB, memória virtual por processo a 3 GiB e
extração a 30 segundos. Esses são limites do diagnóstico, não alterações nos
experimentos existentes. Para feedback rápido, o sistema futuro deve registrar
timeout/falha do coletor e continuar com o feedback disponível. Traces enormes
podem tornar a coleta muito mais lenta que os exemplos deste piloto.

## Cuidados para montar o pacote futuro

Há fórmulas originais e normalizadas com o mesmo `qid`. Preserve uma identidade
por consulta e fórmula; não una contagens apenas pelo nome. Os vínculos entre
SMT Scope e eventos `OnClause` ainda precisam ser validados ao integrar os dois
coletores. O catálogo do trace também contém fórmulas internas do solver; não
substitui a varredura do AST da entrada usada pelo bloco existente de fórmulas
sem eventos observados.

O piloto exporta métricas e fórmulas para auditoria. O futuro prompt pode manter
o formato solicitado, sem `patterns_smt` separado e sem `exposed_instances`.
Instanciações e seus literais continuam sendo evidências distintas das métricas
do SMT Scope. Não se deve inventar literais para preencher uma correspondência
que não foi estabelecida.

## Reproduzir no WSL

Na raiz do repositório:

```bash
bash scripts/run_smt_scope_metrics_pilot.sh \
  --z3 /home/mariorso/projects/code_verification/.venv/bin/z3
```

O script precisa de Rust/Cargo e Python 3, mas não precisa do pacote Python
`z3-solver`: ele chama o binário informado. O primeiro build baixa dependências;
os seguintes reutilizam o cache nativo. `report.json` registra comandos, hashes,
resultados, durações e erros. Cada caso preserva uma cópia da entrada e um trace
comprimido representativo. `validation.json` e `example-metrics.json` registram
a auditoria da execução local realizada nesta tarefa.

Fontes upstream: [repositório e geração de traces](https://github.com/viperproject/smt-scope),
[métricas da interface](https://github.com/viperproject/smt-scope/blob/665f9263c6102ff63494dafb39976d015c675951/smt-scope-gui/src/screen/file/summary.rs),
[multiplicatividade](https://github.com/viperproject/smt-scope/blob/665f9263c6102ff63494dafb39976d015c675951/smt-scope-lib/src/analysis/redundancy.rs),
[comportamentos](https://github.com/viperproject/smt-scope/blob/665f9263c6102ff63494dafb39976d015c675951/smt-scope-lib/src/analysis/problem_behaviour.rs).
