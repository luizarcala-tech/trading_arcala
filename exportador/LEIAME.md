# Exportador diário do MT5 para a Mesa (v1.00)

> **Usa Mac?** Este script é só para Windows. No Mac, use o robô `ExportadorMesa.mq5` e o `mac/instalar_mac.sh` (manual em `mac/LEIAME_Mac.md`).

Um script Python que roda sozinho no seu Windows uma vez por dia. Ele lê do MetaTrader 5:

- velas **H4 e D1 de todos os ativos** da corretora;
- velas **M5 do XAUUSD** e de qualquer ativo que você negociou nos últimos 60 dias;
- o **histórico de operações**, as **posições abertas** e o **saldo/patrimônio** da conta.

Ele grava tudo em texto na pasta `MesaTrading`, que o Google Drive sincroniza. A Mesa e o analista semanal leem de lá.

**Ele só lê.** Não abre, não muda e não fecha ordens. Nenhuma senha fica no script: ele usa a sessão que já está logada no seu MT5.

É **incremental**: a primeira vez baixa todo o histórico que a corretora entrega (pode levar de minutos a algumas horas, conforme o número de ativos). Depois, cada dia só acrescenta o que é novo, em poucos minutos.

## Espaço no Google Drive

Estimativa (cada vela ocupa cerca de 60 bytes em texto; confira com `--listar`, que mostra o número de ativos da sua corretora):

| O quê | Primeira carga | Cresce por ano |
|---|---|---|
| H4 + D1 de 1 ativo | ~0,5 a 1,5 MB (conforme o histórico da corretora) | ~0,12 MB |
| H4 + D1 de 1.000 ativos | ~0,5 a 1,5 GB | ~120 MB |
| M5 do ouro | ~4,5 MB por ano de histórico | ~4,5 MB |
| Operações e conta | menos de 5 MB | menos de 5 MB |

Com 1.000 ativos, **reserve uns 2 GB** e conte com **~150 MB a mais por ano**. Os 15 GB grátis do Google dão para muitos anos. São estimativas: o número exato de ativos e o tamanho do histórico dependem da Pepperstone.

Cada ano fica num arquivo separado, então o Drive só reenvia os arquivos do ano corrente.

## Instalação (uma vez só, ~15 minutos)

### 1. Python

1. Baixe o Python 3 em https://www.python.org/downloads/windows/ e instale. **Marque "Add python.exe to PATH"** na primeira tela.
2. Abra o **Prompt de Comando** e rode:
   ```
   py -m pip install MetaTrader5 pandas
   ```

### 2. MetaTrader 5

1. Abra o MT5 e entre na sua conta (demo ou real). Marque **"Salvar senha"** no login, para o MT5 entrar sozinho quando o script abri-lo.
2. Em **Ferramentas > Opções > Gráficos**, ponha **"Máx. de barras no gráfico"** em **Ilimitado** (sem isso o MT5 entrega só ~100 mil velas, ~1 ano e meio de M5). Feche e abra o MT5.

### 3. Copiar o exportador

Baixe a pasta `exportador` (o pacote `Exportador_MT5_v1.00.zip`) e descompacte em, por exemplo, `C:\MesaTrading\exportador`.

### 4. Primeiro teste (à mão)

No Prompt de Comando:
```
cd C:\MesaTrading\exportador
py exportar_diario.py --listar
py exportar_diario.py
```
O primeiro comando mostra quantos ativos há e o espaço estimado por ano. O segundo faz a primeira carga. Deixe terminar. No fim aparece "fim em N s". O caminho da pasta onde ele gravou aparece na primeira linha ("pasta ...").

Se aparecer um AVISO de "veio o máximo de 100000 velas", volte ao passo 2.2, depois apague a pasta daquele tempo (por exemplo `dados\barras\M5`) e rode de novo.

### 5. Ligar a pasta ao Google Drive

O script grava, por padrão, em:
```
C:\Users\<você>\AppData\Roaming\MetaQuotes\Terminal\Common\Files\MesaTrading
```
É a mesma pasta onde os robôs (Blue Dragon e outros) gravam o CSV deles, então uma sincronização só cobre tudo.

No **Google Drive para computador**: ícone do Drive > engrenagem > **Preferências** > **Meu computador** > **Adicionar pasta** > escolha a pasta acima > **Sincronizar com o Google Drive** > Concluído. (Os nomes dos menus podem mudar um pouco conforme a versão do Drive.)

(Outra opção: gravar direto no Drive com `--pasta "G:\Meu Drive\MesaTrading"`. Troque `G:` pela letra do seu Drive. Nesse caso os CSV dos robôs continuam na pasta Common.)

### 6. Agendar todo dia

No PowerShell, dentro da pasta do exportador:
```
powershell -ExecutionPolicy Bypass -File .\instalar_tarefa.ps1
```
Isso cria a tarefa **"MesaTrading - exportar MT5"** para rodar **todo dia às 6:30**. Se o PC estiver desligado nessa hora, ela roda assim que ele ligar. Ela roda com o seu usuário, então precisa que você esteja logado no Windows.

Para outro horário ou pasta:
```
powershell -ExecutionPolicy Bypass -File .\instalar_tarefa.ps1 -Hora 05:45 -Opcoes '--pasta "G:\Meu Drive\MesaTrading"'
```
Para testar na hora: `Start-ScheduledTask -TaskName "MesaTrading - exportar MT5"`.
Para remover: `Unregister-ScheduledTask -TaskName "MesaTrading - exportar MT5"`.

## O que aparece na pasta

```
MesaTrading/
  dados/barras/H4/2026/XAUUSD_H4_2026.csv   velas no mesmo formato do Símbolos > Barras do MT5
  dados/barras/D1/...   dados/barras/M5/...
  dados/simbolos.csv                         lista de ativos (nome, descrição, dígitos, contrato)
  conta/posicoes_<conta>.csv                 posições fechadas (a aba Robôs da Mesa e o analista leem)
  conta/negocios_<conta>.csv                 todos os negócios, inclusive depósitos e saques
  conta/abertas_<conta>.csv                  posições abertas na hora da exportação
  conta/conta_<conta>.csv                    saldo, patrimônio e margem, uma linha por dia
  exportar_log.txt, ultima_exportacao.json   o que aconteceu em cada execução
```

Os arquivos da pasta `conta` têm dados da sua conta. Eles ficam no seu Drive e nunca vão para o repositório (que é público).

## Opções

| Opção | Padrão | Para quê |
|---|---|---|
| `--pasta` | Common\Files\MesaTrading | onde gravar |
| `--tempos` | `H4,D1` | tempos de todos os ativos |
| `--grupo` | todos | filtro de ativos, ex.: `"*USD*,XAU*"` |
| `--detalhe` | `M5` | tempo curto dos ativos operados (vazio desliga) |
| `--detalhe-ativos` | `XAUUSD` | ativos que sempre têm o tempo curto (separe por vírgula) |
| `--operados-dias` | `60` | também baixa o tempo curto do que foi negociado nesses dias |
| `--terminal` | | caminho do `terminal64.exe`, se houver mais de um MT5 |
| `--sem-precos`, `--sem-conta` | | pula uma das partes |

## Problemas comuns

- **"Não conectei ao MetaTrader 5"**: o MT5 não está instalado no caminho padrão ou não abriu. Use `--terminal "C:\Program Files\Pepperstone MetaTrader 5\terminal64.exe"` (confira o caminho no atalho do MT5).
- **Terminal abre pedindo senha**: entre uma vez com "Salvar senha" marcado.
- **A tarefa não rodou**: abra o Agendador de Tarefas, procure "MesaTrading - exportar MT5" e veja "Último resultado". O `exportar_log.txt` mostra cada execução.
- **Para baixar de novo um ativo do zero**: apague os arquivos dele em `dados\barras\<TEMPO>\` e rode o script.

## Do lado da Mesa

- Resultados por robô: na aba **Robôs**, importe `conta/posicoes_<conta>.csv` (aceita CSV).
- Analista: `python3 tools/analista.py --excel posicoes_<conta>.csv` (aceita o CSV do exportador como se fosse o Excel).
- Preços para pesquisa: `python3 tools/juntar_barras.py PASTA_MesaTrading --ativos XAUUSD --tempo M5 --saida PASTA` junta os anos num arquivo só, no formato que o `montar_dados.py` e o motor de pesquisa já leem.
