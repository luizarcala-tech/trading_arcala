# Mesa de pesquisa de trading

Ferramenta de pesquisa (não de recomendação) para estudar correlação com defasagem entre ativos e testar sinais com backtest dentro e fora da amostra.

- `index.html`: o painel. Abre direto no navegador, sem servidor.
- `exportar_mt5.py`: lê o histórico do seu MetaTrader 5 e gera o CSV que o painel carrega.

## Como funciona

O GitHub só guarda o código. Quem conversa com o MetaTrader é o script Python, rodando no **seu Windows**, com o terminal MT5 aberto. O painel não acessa o MT5 diretamente: ele lê o CSV que o script gera.

```
MetaTrader 5 (logado na demo) → exportar_mt5.py → XAUUSD_M15.csv → index.html
```

## Atualização automática (robô + Google Drive)

1. **Robô no MT5:** copie `RoboMesa.mq5` para *Arquivo → Abrir pasta de dados → MQL5 → Experts*, compile no MetaEditor (F4, depois F7) e arraste *RoboMesa* para um gráfico. Ele só lê preços e grava, a cada 15 minutos, `mesa_ultimos_dias.csv` em `%APPDATA%\MetaQuotes\Terminal\Common\Files\MesaTrading`.
2. **Google Drive para computador:** em *Preferências → Meu computador → Adicionar pasta*, escolha essa pasta `MesaTrading` e marque *Sincronizar com o Google Drive*.
3. Todo dia às 6:43 o Claude lê os arquivos no seu Drive, atualiza os dados de `data/` e publica a Mesa.

No Mac, quem grava os preços é o `ExportadorMesa.mq5`, e o `exportador/mac/consolidar.sh` junta tudo em poucos arquivos (`MesaTrading/consolidado`). Deles saem as abas **Mercado** (tendência, correlações, dias anormais) e **Laboratório** (teste de ideias no ouro, H4 de 2011 até hoje).

## Caminho mais fácil: sem Python

A Mesa está no ar em https://luizarcala-tech.github.io/trading_arcala/ e aceita os arquivos que o próprio MetaTrader 5 exporta.

- **Preços:** no MT5, *Exibir → Símbolos* (Ctrl+U), aba *Barras*. Escolha o ativo e o tempo gráfico (M5, M15 ou H1), clique em *Solicitar* e depois em *Exportar*. Repita para o ativo principal e cada ativo-guia. Na Mesa, em "Testar com seus próprios dados", selecione todos os arquivos de uma vez, confira o ativo principal e clique em *Montar*.
- **Suas ordens:** na *Caixa de Ferramentas*, aba *Histórico*, botão direito, *Relatório*, salvar em HTML. Na Mesa: *Aprender → Importar minhas ordens*.

- **Notícias reais:** já vêm dentro da Mesa, do calendário oficial do BLS (CPI e Payroll), do BEA (PCE e PIB) e do Federal Reserve (FOMC). O fuso da corretora é estimado pelos próprios preços, a partir do salto na hora de cada notícia. Não precisa fazer nada.
- **Opcional, calendário completo do MT5:** use o script `ExportarCalendario.mq5`, que não precisa de Python.
  1. No MT5: *Arquivo → Abrir pasta de dados → MQL5 → Scripts*. Copie o `ExportarCalendario.mq5` para lá.
  2. Abra o MetaEditor (F4), abra o arquivo e clique em *Compilar* (F7).
  3. No MT5, painel *Navegador → Scripts*, arraste *ExportarCalendario* para qualquer gráfico e clique em OK.
  4. O `calendario_mt5.csv` aparece em *Arquivo → Abrir pasta de dados → MQL5 → Files*. Selecione-o na Mesa junto com os arquivos de preços.
- **DXY:** se a corretora não tiver o índice do dólar, exporte EURUSD, USDJPY, GBPUSD, USDCAD e USDCHF (e USDSEK, se houver). A Mesa calcula o DXY pela fórmula da ICE.
- Tudo o que foi carregado fica guardado no navegador e volta sozinho ao abrir a página.

Os nomes dos menus podem variar um pouco conforme a versão e o idioma do MT5.

O caminho com Python, abaixo, continua valendo para quem quiser automatizar.

## Instalação passo a passo (Windows)

### 1. Ferramentas (uma vez só)

1. **Python**: baixe em python.org/downloads. Na primeira tela do instalador, marque **"Add python.exe to PATH"**. Confira na página do pacote MetaTrader5 no PyPI quais versões do Python ele suporta antes de escolher.
2. **GitHub Desktop**: baixe em desktop.github.com e entre com sua conta do GitHub.
3. **MetaTrader 5**: instale pela área do cliente da sua corretora e entre na **conta demo**.

### 2. Criar o repositório

1. No GitHub Desktop: *File → New repository*. Nome: `mesa-trading`. Escolha uma pasta, por exemplo `Documentos\GitHub`.
2. Copie para essa pasta os arquivos deste pacote: `index.html`, `exportar_mt5.py`, `requirements.txt`, `.gitignore` e este `README.md`.
3. No GitHub Desktop, escreva um resumo ("versão inicial") e clique em *Commit to main*.
4. Clique em *Publish repository* e **mantenha marcado "Keep this code private"**.

### 3. Instalar as dependências

1. No GitHub Desktop: *Repository → Open in Command Prompt* (ou abra o terminal na pasta do projeto).
2. Rode:

```
python -m pip install -r requirements.txt
```

### 4. Conectar ao MetaTrader e exportar

1. Deixe o MetaTrader 5 **aberto e logado na demo**.
2. Descubra os nomes exatos dos símbolos na sua corretora:

```
python exportar_mt5.py --listar
python exportar_mt5.py --listar --filtro "*XAU*"
```

3. Exporte os dados, usando os nomes que apareceram na lista:

```
python exportar_mt5.py --alvo XAUUSD --guias EURUSD,USDJPY,GBPUSD,XAGUSD --tf M15 --barras 3000
```

Isso gera `XAUUSD_M15.csv` na pasta. O `.gitignore` impede que os dados subam para o GitHub.

### 4b. Exportar suas ordens (para lições e resultados)

```
python exportar_mt5.py --ordens --dias 30
```

Gera `ordens_mt5.csv`. Na Mesa: aba **Aprender → Importar minhas ordens**. Se a conta for em dólar, escolha "Dólares" e informe o câmbio. Confira na documentação do pacote MetaTrader5 se os nomes `history_deals_get` e `DEAL_ENTRY_*` continuam os mesmos na sua versão.

### 5. Abrir o painel

1. Dê dois cliques em `index.html` para abrir no navegador.
2. Role até **"Testar com seus próprios dados (CSV)"** e escolha o arquivo gerado.

## Cuidados

- O script usa a sessão já aberta no terminal. **Nunca coloque login ou senha no código**, nem no repositório.
- O script só lê dados. Nenhuma ordem é enviada.
- Índices, juros e o índice do dólar podem ter nomes diferentes na corretora, ou não existir como símbolo. Confira com `--listar`.
- Horários vêm do servidor da corretora, que não é o horário de Brasília.

## Problemas comuns

| Mensagem | O que fazer |
|---|---|
| `Não conectei ao MetaTrader 5` | Abra o terminal e faça login antes de rodar o script. |
| `Pacote MetaTrader5 não encontrado` | Rode o passo 3. O pacote só funciona no Windows. |
| `X: não existe nesta corretora` | Rode `--listar` e copie o nome exato. |
| `Só N barras em comum` | Aumente `--barras` ou troque um guia que negocia em horários diferentes. |
