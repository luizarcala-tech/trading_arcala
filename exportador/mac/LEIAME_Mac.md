# Exportador da Mesa no Mac (v1.01, 21/12/2026)

O exportador em Python (`exportar_diario.py`) **não roda no Mac**: a biblioteca `MetaTrader5` do Python só existe para Windows (no PyPI só há pacote `win_amd64`). No Mac a mesma tarefa fica dividida em duas partes:

1. **`ExportadorMesa.mq5`**: um robô (EA) que roda **dentro do MT5**. Ele só lê dados (velas, operações, posições e saldo) e grava os arquivos na pasta `MesaTrading` do MT5, com os mesmos nomes e colunas do exportador do Windows. **Não abre, não muda e não fecha ordens**, e não precisa do botão Algo Trading ligado.
2. **`instalar_mac.sh`**: um script que cria uma tarefa do macOS para copiar essa pasta para o **Google Drive a cada 15 minutos**. O MT5 do Mac guarda a pasta escondida dentro de `~/Library`, onde o Google Drive não chega sozinho.

Os CSV dos robôs (por exemplo `BlueDragon_<conta>.csv`) ficam na mesma pasta, então também vão para o Drive. É de lá que o analista de sábado lê.

Ainda não foi testado num Mac real. O robô não foi compilado aqui, e o script só foi testado numa simulação de pastas.

## Antes de começar

- MT5 para Mac instalado e logado na sua conta Pepperstone.
- **Google Drive para computador** instalado e logado (https://www.google.com/drive/download/).

## Passo a passo (~15 minutos)

### 1. MT5: histórico completo

Vá em **Ferramentas → Opções → Gráficos**, ponha **"Máx. de barras no gráfico" = Ilimitado** e reinicie o MT5. Sem isso, o MT5 entrega só ~100 mil velas por ativo.

### 2. Instalar o robô

1. No MT5: **Arquivo → Abrir pasta de dados**. No Finder, entre em `MQL5` → `Experts` e copie para lá o `ExportadorMesa_v1.00.mq5`.
2. Abra o **MetaEditor** (tecla F4 ou o botão "IDE"), abra o arquivo e clique em **Compilar** (F7). O resultado tem que ser **0 erros**. Se der erro, me mande um print.
3. No MT5, abra um gráfico **só para ele**, por exemplo um gráfico novo do EURUSD. Ele não pode ficar no mesmo gráfico do Blue Dragon, porque cada gráfico só aceita um robô.
4. Em **Navegador → Expert Advisors**, arraste o **ExportadorMesa** para esse gráfico e clique em OK. Os parâmetros padrão servem.
5. No canto do gráfico aparece "ExportadorMesa 1.00: ...". A primeira exportação começa em 10 segundos.
   - A **primeira carga** baixa o histórico de todos os ativos da corretora e pode levar de minutos a algumas horas.
   - O andamento aparece na aba **Experts** (embaixo, na Caixa de Ferramentas) e no arquivo `exportar_log.txt`.
   - Para começar mais leve, coloque em "Só estes ativos" algo como `XAUUSD,XAGUSD,EURUSD,US500`.

### 3. Copiar para o Google Drive

1. Abra o app **Terminal**. Ele fica em Aplicativos → Utilitários.
2. Vá até a pasta onde você descompactou o pacote e rode o script. Se descompactou em Downloads:
   ```
   cd ~/Downloads/Exportador_MT5_Mac_v1.00
   bash instalar_mac.sh
   ```
3. Ele mostra a pasta de origem (MT5) e a de destino (`Meu Drive/MesaTrading`) e faz a primeira cópia na hora. Depois, copia sozinho **a cada 15 minutos** e sempre que o Mac liga.
4. Se você tem mais de uma conta no Google Drive, passe a pasta certa:
   `bash instalar_mac.sh "/Users/SEU_USUARIO/Library/CloudStorage/GoogleDrive-SEU_EMAIL/Meu Drive"`

**Se o macOS pedir permissão** para o Terminal ou o bash acessar arquivos, clique em **Permitir**.

Se o registro (`~/Library/Application Support/MesaTradingSync/sincronizar.log`) mostrar "ERRO na cópia", libere o acesso: **Ajustes do Sistema → Privacidade e Segurança → Acesso Total ao Disco → +**. Aperte Cmd+Shift+G, digite `/bin/bash` e adicione. Não tenho certeza se o seu macOS vai exigir isso; em muitos casos não precisa.

### 4. Conferir

No Google Drive (no navegador), a pasta **MesaTrading** deve ter `conta/`, `dados/`, `exportar_log.txt` e `ultima_exportacao.json`. Me avise quando aparecer, que eu confiro os arquivos pelo Drive.

## Como funciona no dia a dia

- O robô exporta a cada **6 horas** enquanto o MT5 está aberto. Dá para mudar em "Exportar a cada X horas".
- Ele é incremental: guarda a última vela de cada série em `dados/estado_barras.txt` e só acrescenta o que é novo.
- Com o Mac dormindo ou o MT5 fechado nada é exportado. Quando você abre de novo, ele pega tudo o que faltou.
- Uma série que ainda está carregando o histórico na corretora fica para a próxima exportação. O registro mostra quantas ficaram.

## Desligar

- Tire o robô do gráfico (botão direito → Expert Advisors → Remover).
- No Terminal: `bash instalar_mac.sh --remover`. Os arquivos que já estão no Drive continuam lá.

## Parâmetros do robô

| Parâmetro (como aparece no MT5) | Padrão | O que faz |
|---|---|---|
| Exportar a cada X horas | 6 | Intervalo entre exportações |
| Tempos de TODOS os ativos | H4,D1 | Tempos gráficos exportados de todos os ativos |
| Só estes ativos nos tempos longos | (vazio = todos) | Lista separada por vírgula para limitar |
| Tempo curto dos ativos operados | M5 | Vazio desliga |
| Ativos que sempre têm o tempo curto | XAUUSD | Além dos ativos que você negociou |
| Também o tempo curto dos ativos negociados nestes últimos dias | 60 | 0 desliga |
| Máximo de velas na primeira carga | 100000 | Por série |
| Séries por passo | 15 | Menos = MT5 mais leve durante a exportação |
| Exportar operações e conta / Exportar velas | sim / sim | Liga e desliga cada parte |
