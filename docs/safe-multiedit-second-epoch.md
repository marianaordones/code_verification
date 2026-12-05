# Mais uma época do adapter de reparo localizado

O trainer anterior tinha `--resume`, destinado a retomar uma execução interrompida, com checagem estrita da configuração e restauração do optimizer/scheduler. Isso não iniciava corretamente uma nova época depois de finalizar o treino: o cosine scheduler já estava no fim. Agora `--init-adapter` carrega os pesos LoRA existentes como treináveis e inicia uma nova etapa, com novo optimizer/scheduler. Não se trata de uma continuação matematicamente equivalente a um único treino de duas épocas com cosine definido desde o início.

O launcher mantém dados/splits e QLoRA/máscara assistant-only. Faz uma época adicional, reduz LR de 1e-4 para 2e-5, com novo warmup de 3% e cosine, e usa seed/data_seed 20261201. A taxa menor é uma escolha inicial conservadora, não um valor otimizado. Checkpoints e avaliação continuam a cada 100 passos. O adapter inicial e os dados são validados por hashes/proveniência; a saída é separada. A origem deve ser o adapter final do treino localizado, não o adapter antigo de geração de arquivo completo.

Atualize `scripts/train_safe_sft.py`, `scripts/sft_continuation.py`, `scripts/train_safe_multiedit_continue.py`, `scripts/submit_safe_multiedit_continue.sh`, `scripts/slurm/safe_multiedit_continue.slurm` e `tests/test_sft_continuation.py`. O runtime existente é reutilizado. O wrapper novo permite somente a atualização do trainer, se o hash histórico dele coincide com a proveniência do adapter; mantém as verificações do conversor/editor/prompts e dos dados. Não é preciso reconverter o dataset.

Da raiz do projeto no cluster:

```bash
bash scripts/submit_safe_multiedit_continue.sh train
```

Padrões: origem `results/safe-multiedit-sft-v1/adapter`, dados `data/safe/sft-local-multiedit-v1`, saída `results/safe-multiedit-sft-epoch2-v1`. Solicita uma A100 em high_performance, QoS high, sem nodelist, até 72 horas. O treino anterior localizado durou cerca de 11h22; esse é um ponto de referência, não garantia de duração nesta alocação.

Se os caminhos forem outros:

```bash
SFT_INIT_ADAPTER=results/MEU_TREINO/adapter \
SFT_DATA=data/safe/MEU_DATASET_LOCALIZADO \
SFT_CONTINUE_OUTPUT=results/safe-multiedit-sft-epoch2-v1 \
bash scripts/submit_safe_multiedit_continue.sh train
```

Smoke opcional de dois passos: `bash scripts/submit_safe_multiedit_continue.sh smoke`. Salva em um diretório com sufixo `-smoke`; nunca usar esse adapter para substituir o treino completo. Rodar train depois sempre começa do adapter final da época anterior, não do smoke.

Se a nova etapa cair, retomá-la com o mesmo comando acrescentando `--resume results/safe-multiedit-sft-epoch2-v1/checkpoint-N`. Não usar o checkpoint do treino anterior como `--resume` para iniciar esta etapa.

O novo adapter fica em `results/safe-multiedit-sft-epoch2-v1/adapter`. O Trainer reportará epoch 1.0 para esta etapa adicional; a proveniência registra a origem e cumulative_epochs=2. Não substitua a época 1: compare ambas na avaliação com os mesmos candidatos/sementes e braços com/sem internals. Mais treino não implica automaticamente maior benefício dos internals.
