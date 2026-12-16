# RedDragonPT: histórico de versões

Versão atual: **1.13**

Regra: toda mudança no RedDragonPT sobe a versão (`#property version`, cabeçalho e painel) e ganha uma linha aqui.
Cópias de cada versão ficam na pasta do projeto em `robos/versoes/`.

| Versão | Data | O que mudou |
|---|---|---|
| 1.13 | 16/12/2026 | Janela de horário para cestas novas (`InpHoraInicio`/`InpHoraFim`); stop da cesta e proteção de equity opcionais no modo Original (desligados por padrão); NextBarOpen vale nos dois modos; preset `Candidato113` (melhor de 100 cenários, ainda negativo em 2026) |
| 1.12 | 16/12/2026 | Valor do pip = 1 ponto (US$0,01), confirmado no histórico real do RedDragon: alvo US$0,20 do preço médio, passo US$0,22, lote x1,59, níveis só na abertura da vela M1 |
| 1.11 | 16/12/2026 | Valores do .set do RedDragon: lote 0,1, RSI em H2 (16386), NextBarOpen, desvio de 10 pontos. Compilou com 0 erros no MT5 do usuário |
| 1.10 | 16/12/2026 | Painel e botões em português, travas (margem, lote total, perda diária, notícias, novas tentativas), registro em CSV, presets .set |
| 1.00 | 16/12/2026 | Primeira versão: modo Original (parâmetros do RedDragon) e modo Protegido (regras do GradeProtegida) |
