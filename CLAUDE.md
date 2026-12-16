# Mesa de pesquisa de trading

## Deploy automático (regra do dono do projeto)
- O site roda no GitHub Pages a partir da branch `main`, pasta raiz: https://luizarcala-tech.github.io/trading_arcala/
- Todo push na `main` publica sozinho em 1 a 2 minutos. Não há etapa manual.
- Toda melhoria feita na Mesa deve ir para a `main` deste repositório no mesmo turno em que fica pronta, sem esperar pedido. Não abra pull request para isso, a menos que o dono peça.
- Antes do push, confira a sintaxe do JavaScript do `index.html` (extraia os blocos `<script>` e rode `node --check`). Não publique com erro.
- Depois do push, confira que o workflow "pages build and deployment" terminou com sucesso (`gh api repos/luizarcala-tech/trading_arcala/actions/runs?per_page=1`).
- A mesma melhoria também vai para o artifact da Mesa no Claude (slug 62d8fd4f-489f-4fda-9b47-a690389ebc6f), para as duas versões ficarem iguais.

## Arquivos
- `index.html`: o painel inteiro, sem build. Fora do Claude, salva no localStorage; dentro do Claude, usa `window.claude` quando existe.
- `ExportarCalendario.mq5`: script MQL5 que exporta o calendário econômico do MT5 (calendario_mt5.csv, separado por tab). Ainda não foi compilado num MT5 real.
- `exportar_mt5.py`: roda no Windows do usuário, com o MetaTrader 5 aberto. Só lê dados.
- `OFFCAL` no index.html: datas oficiais de CPI e Payroll (bls.gov) e FOMC (federalreserve.gov), em UTC. Cobre até dez/2027 (atualizado em 16/12/2026).
- `data/mercado.json`: preços públicos de mercado que a Mesa carrega sozinha ao abrir (site e artifact). Quando o dono enviar novos exports do MT5 (Símbolos → Barras) na conversa, copie-os para uma pasta e rode `python3 tools/montar_dados.py PASTA`; depois faça push e publique `index.html` e `data/mercado.json` no artifact. Nunca coloque ordens nem dados da conta aqui.
- `RoboMesa.mq5`: robô (EA) do MT5 que só lê preços e grava `Common\Files\MesaTrading\mesa_ultimos_dias.csv` a cada 15 min. O Google Drive para computador sincroniza essa pasta. A tarefa diária acha o arquivo no Drive (busca por título `mesa_ultimos_dias`), lê o texto com read_file_content, salva numa pasta temporária e roda `python3 tools/montar_dados.py ARQUIVO --atualizar`. Ainda não foi compilado num MT5 real.
- `OuroFaixa.mq5`: robô (EA) de ouro com SL e TP fixos em cada ordem (rompimento da faixa 1h-9h do servidor, stop 0,5 da faixa, alvo 2R, risco 0,5%). Pesquisa em `tools/pesquisa_ouro.py` (ganhou em 2026). Teste em histórico longo em `tools/historico_ouro.py` (ticks Dukascopy de github.com/FX-Data/FX-Data-XAUUSD-DS, mai/2011 a jun/2018): perdeu em 6 de 8 anos, PF 0,86. Não serve para dinheiro real. Ainda não foi compilado num MT5 real.
- `GradeProtegida.mq5`: grade estilo RedDragon (cestas de compra e venda, alvo pelo preço médio) com máx 5 níveis, multiplicador 1,0, passo 3 ATR e alvo 2 ATR de H1, stop da cesta com risco 1% do saldo, proteção de equity 5%, filtros EMA200 H1 e volatilidade, fecha na sexta. Pesquisa em `tools/pesquisa_grade.py` (ticks Dukascopy convertidos para M1 em `data/historico_m1/`, fora do git): não quebrou em nenhuma janela, mas perdeu em 7 de 8 anos (2011-2018) e ficou ~0 em 2026; nenhuma das 768 variantes ganhou em 2011-2014. Não serve para dinheiro real. Ainda não foi compilado num MT5 real.
- `RedDragonPT.mq5`: reprodução em português do RedDragon v1.03 (Logic 1) deduzida dos parâmetros do usuário, sem o código-fonte original. Input `InpModo`: ORIGINAL (lote 0,1 do .set FixedLot1, passo 22 pips, alvo 20 pips do médio, mult 1,59, até 40 ordens, RSI H2 20/80 (TimeFrameRsi 16386 = H2), NextBarOpen, slip 10, sem stop, para em +50%) ou PROTEGIDO (padrão; mesmas regras do GradeProtegida). O original foi ao stop-out em 100% das janelas do teste; os parâmetros originais com stop e proteção sangram até zerar pelo custo. Ainda não foi compilado num MT5 real.
  v1.10 (16/12/2026): painel e botões em português (pausar, fechar compras/vendas/tudo), travas (nível de margem, lote total, perda diária, notícias USD pelo calendário do MT5, novas tentativas), registro CSV em Common\Files\MesaTrading. Presets em `presets/` (.set em UTF-16: Original, Protegido, Conservador) e manual em `presets/LEIAME.md`. O usuário enviou o RedDragon só compilado (.ex5): não descompilar; comparar pelo relatório do Testador.
- Nunca coloque login, senha ou token no repositório (ele é público).
