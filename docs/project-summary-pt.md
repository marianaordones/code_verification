# Descrição curta do projeto

Investigo como modelos de linguagem podem aproveitar informações internas de solucionadores SMT para reparar provas de programas. Em vez de fornecer apenas mensagens de falha do verificador, o projeto transforma evidências da busca — como fórmulas quantificadas, instanciações e perfis de atividade — em feedback compacto e interpretável. Os experimentos usam programas Rust/Verus e o solver Z3, mantendo a verificação formal como critério de aceitação dos reparos. Em uma comparação preliminar pareada no benchmark Solver Needs, o uso de internals aumentou os reparos de 105 para 133 em 462 problemas, um ganho relativo de aproximadamente 27%. O trabalho explora quais informações ajudam, como apresentá-las ao modelo e como combinar aprendizado de máquina e raciocínio simbólico de forma verificável.

Repositório: https://github.com/marianaordones/code_verification

O percentual é um aumento relativo no número de reparos daquela comparação, não um aumento de 27 pontos percentuais nem uma garantia para qualquer configuração.
