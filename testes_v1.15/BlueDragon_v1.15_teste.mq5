//+------------------------------------------------------------------+
//| BlueDragon.mq5  (v1.15)                                          |
//| Robô próprio da Mesa para ouro (XAUUSD). O oposto do RedDragon:  |
//| segue a tendência, corta a perda cedo e deixa o ganho correr.    |
//|                                                                  |
//| REGRA                                                            |
//|  1. Sinal no tempo gráfico InpTempo (padrão H4), só com a vela   |
//|     fechada: fechou acima da máxima das InpCanal velas           |
//|     anteriores = compra; abaixo da mínima = venda.               |
//|  2. Entra na abertura da vela seguinte.                          |
//|  3. Stop = InpStopATR x ATR(14) do mesmo tempo gráfico, gravado  |
//|     na ordem. Alvo = InpAlvoRR x o stop (padrão 3 para 1).       |
//|  4. Zero a zero: quando uma vela fecha InpZeroAZeroR vezes o     |
//|     risco a favor, o stop vai para a entrada (+ folga de custo). |
//|  5. NOVO NA 1.11 (trava de lucro): quando uma vela fecha         |
//|     InpTravaR (1,25) vezes o risco a favor, o stop sobe para a   |
//|     entrada + InpTravaNivelR (0,5) vezes o risco.                |
//|  6. Piramidar: com a posição já no zero a zero, um sinal novo no |
//|     MESMO sentido abre mais uma, até InpMaxPosicoes (2). A nova  |
//|     arrisca InpRiscoCamadaPct (50%) do risco da primeira. Só uma |
//|     posição por vez corre risco; a outra já tem o stop na entrada|
//|  7. Lote calculado para perder InpRiscoPct do saldo no stop.     |
//|  8. NOVO NA 1.12 (mão pela força da tendência): com InpModoMao = |
//|     Faixas, o risco muda conforme a distância do fechamento até  |
//|     a EMA200 do mesmo tempo, em ATR, a favor da operação:        |
//|     abaixo de 2 ATR 75% do risco, de 2 a 5 ATR 100%, acima 150%. |
//|     Nenhuma entrada é pulada; só muda o tamanho.                 |
//|                                                                  |
//| PESQUISA DA 1.11 (tools/pesquisa_bluedragon_111.py)              |
//|  Ouro 2011-2026 completo: Dukascopy 2011-16, HistData 2017-25,   |
//|  M5 e H4 do MT5 do dono (sinais pelas velas H4 da corretora).    |
//|  Conferência com o Testador: 450 de 496 entradas da 1.0 iguais;  |
//|  posições da 1.1 casadas com diferença de R ~0.                  |
//|  Swap do Testador, risco 1%:                                     |
//|   2017-2026: 1.0 +43%, queda 24%, PF 1,14 (no MT5: +53%, 22%)    |
//|              1.11 +85%, queda 16%, PF 1,22                       |
//|              1.1 antiga +54%, queda 37% (no MT5: +29%, 39%)      |
//|   2011-2018: 1.0 +19% (queda 20%); 1.11 +55% (queda 22%)         |
//|   2019-2026: 1.0 +46% (queda 21%); 1.11 +67% (queda 16%)         |
//|  O Testador do MT5 é quem decide. Ainda não compilada.           |
//+------------------------------------------------------------------+
// VERSÃO 1.15 (26/12/2026, VERSÃO DE TESTE, só para o Testador; com InpFiltroOB desligado opera igual à 1.14)
//  - InpFiltroOB (padrão desligado): não entra quando há um order block contrário do mesmo tempo, ainda não tocado,
//    a até InpOBDistATR (6) ATR à frente do fechamento. Vale também para a posição somada. Registro: "sem_entrada".
//  - Pesquisa: tools/pesquisa_orderblock.py e robos/pesquisas/OrderBlock_Ouro_BD_2026-12-26.md. Não aprovada para a demo.
// VERSÃO 1.14 (22/12/2026, só o registro; regras e operações iguais à 1.13)
//  - No Testador o CSV vai para Testador_BlueDragon_<conta>.csv; antes os testes entravam no
//    mesmo arquivo da demo e a Mesa contava as operações de teste como se fossem da conta.
// VERSÃO 1.13 (21/12/2026, só visual; regras e operações iguais à 1.12)
//  - Painel: altura das linhas, largura do fundo e dos botões medidas com a fonte real (TextGetSize).
//    No Mac (MT5 com Wine) as letras saem maiores e as linhas ficavam umas por cima das outras.
// VERSÃO 1.12 (20/12/2026, a partir da 1.11; com InpModoMao = Fixa fica igual à 1.11)
//  - InpModoMao (padrão Faixas): risco pela força da tendência = (fechamento - EMA InpMaoEMA) / ATR,
//    no sentido da operação, na vela de sinal. Abaixo de InpMaoLimite1 (2): InpMaoFracaPct (75%) do risco;
//    até InpMaoLimite2 (5): InpMaoMediaPct (100%); acima: InpMaoFortePct (150%). Com risco 1% = 0,75% / 1% / 1,5%.
//  - A posição somada continua com InpRiscoCamadaPct (50%) em cima do risco da faixa.
//  - Registro CSV: mesmas colunas; a entrada ganha "mao <N>% forca <X> ATR" no detalhe.
//  - Pesquisa (robos/pesquisas/Risco_Tendencia_e_Stop_BD_2026-12-20.md, motor 2011-2026, swap do Testador):
//    1.11 fixo 1% CAGR 6,3% (queda 22%); faixas 0,75/1/1,5 CAGR 9,4% (queda 24%); faixas 0,5/1/2 CAGR 12,4% (queda 31%).
//    Em 2015-18 as faixas rendem um pouco menos e em 2019-22 a queda sobe (17% x 11%). Ainda não compilada.
// VERSÃO 1.11 (17/12/2026, refeita da 1.1 com o histórico completo 2011-2026)
//  - InpTravaR / InpTravaNivelR (padrão 1,25 / 0,5): segundo degrau do stop depois do zero a zero.
//  - InpRiscoCamadaPct (padrão 50): a posição somada arrisca metade da primeira.
//  - Padrões novos: InpMaxPosicoes 3 -> 2; InpJuntarStops ligado -> desligado (juntar perdeu 76R no Testador).
//  - Com InpMaxPosicoes = 1, InpTravaR = 0 e InpJuntarStops desligado = 1.0 (preset Teste0_Igual10).
// VERSÃO 1.1 (17/12/2026, a partir da 1.0; com InpMaxPosicoes = 1 e as opções novas desligadas = 1.0)
//  - InpMaxPosicoes (padrão 3) e InpJuntarStops (padrão ligado): piramidar a favor da tendência.
//  - InpZeroCobreSwap: o stop do zero a zero sobe para cobrir o swap já pago (desligado: efeito misto).
//  - InpDiasMax: fecha a posição depois de X dias corridos (desligado; 10-12 dias reduziu a queda na simulação).
//  - InpFecharVirada: na virada do dia fecha quem ainda corre risco (desligado; queda menor, lucro menor).
//  - InpPerdaSemanalPct: perda da semana que pausa até segunda (desligado).
//  - Painel: várias posições, risco por operação em dinheiro, quanto os stops perdem ou travam.
//  - Registro CSV: mesmas colunas; o detalhe ganha "pos <número>" e resultado/swap/comissão em toda saída.
//  - Precisa de conta hedge (cada posição com seu stop e alvo). Em conta netting fica com 1 posição.
// VERSÃO 1.0 (16/12/2026, lote A da evolução da 0.10; regras de entrada e saída IGUAIS às da 0.10)
//   - InpModoTamanho: tamanho da operação por risco %, alvo em US$ ou alvo em % do saldo.
//   - InpPerdaDiaPatrimonio: perda do dia medida sobre o patrimônio do início do dia.
//   - InpTempo = Atual: o sinal segue o tempo do gráfico (padrão H4 fixo), com a trava InpTempoMinimo.
//   - InpAvisoLote: avisa na tela quando o lote calculado fica abaixo do mínimo da corretora.
//  NÃO levou da 0.11/0.12: stop móvel ligado, filtro EMA200, meta do dia (pioraram no Testador).
#property copyright "Mesa de pesquisa de trading"
#property version   "1.15"
#property description "Blue Dragon 1.15 (TESTE): rompimento a favor da tendência com stop, alvo 3x, zero a zero, trava de lucro, até 2 posições a favor e mão maior quando a tendência está forte."

#include <Trade\Trade.mqh>

enum ENUM_MODO_TAMANHO
{
   TAM_RISCO_PCT = 0,  // Risco em % do saldo (como a 0.10)
   TAM_ALVO_USD  = 1,  // Alvo em US$ por operação
   TAM_ALVO_PCT  = 2   // Alvo em % do saldo por operação
};

enum ENUM_MODO_MAO
{
   MAO_FIXA   = 0,  // Fixa (como a 1.11)
   MAO_FAIXAS = 1   // Faixas pela força da tendência (distância da EMA em ATR)
};

input group "Sinal"
input ENUM_TIMEFRAMES InpTempo     = PERIOD_H4; // Tempo gráfico do sinal (Atual = o do gráfico onde o robô está)
input ENUM_TIMEFRAMES InpTempoMinimo = PERIOD_H1; // Trava: abaixo deste tempo o robô não liga (Atual = sem trava)
input int    InpCanal             = 20;    // Velas do canal (máxima/mínima anteriores)
input int    InpATRPeriodo        = 14;    // Períodos do ATR
input bool   InpCompras           = true;  // Operar compras
input bool   InpVendas            = true;  // Operar vendas

input group "Stop, alvo e risco"
input ENUM_MODO_TAMANHO InpModoTamanho = TAM_RISCO_PCT; // Como definir o tamanho da operação
input double InpRiscoPct          = 1.0;   // (modo risco %) % do saldo perdido se o stop for atingido
input double InpAlvoUSD           = 1500.0; // (modo alvo em US$) ganho no alvo, em US$; o risco no stop = alvo / InpAlvoRR
input double InpAlvoPct           = 3.0;   // (modo alvo em %) ganho no alvo, em % do saldo; o risco no stop = alvo / InpAlvoRR
input double InpStopATR           = 2.0;   // Stop = X vezes o ATR
input double InpAlvoRR            = 3.0;   // Alvo = X vezes o stop (0 = sem alvo)
input double InpZeroAZeroR        = 1.0;   // Leva o stop para a entrada quando andar X vezes o risco a favor (0 = desliga)
input int    InpFolgaPontos       = 30;    // Folga do zero a zero acima/abaixo da entrada, em pontos (cobre custo)
input double InpTravaR            = 1.25;  // Trava de lucro: quando a vela fechar X vezes o risco a favor... (0 = desliga, como a 1.0)
input double InpTravaNivelR       = 0.5;   // ... o stop sobe para a entrada + X vezes o risco
input double InpTrailATR          = 0.0;   // Depois do zero a zero, stop acompanha a X ATR do fechamento (0 = desliga)
input double InpLoteMaxOrdem      = 5.0;   // Lote máximo por ordem (trava)

input group "Mão pela força da tendência (novo na 1.12)"
input ENUM_MODO_MAO InpModoMao   = MAO_FAIXAS; // Tamanho: fixo ou em faixas pela força da tendência
input int    InpMaoEMA            = 200;   // EMA usada para medir a força (mesmo tempo do sinal)
input double InpMaoLimite1        = 2.0;   // Abaixo desta distância da EMA (em ATR, a favor) = tendência fraca
input double InpMaoLimite2        = 5.0;   // Acima desta distância = tendência forte (entre os dois = média)
input double InpMaoFracaPct       = 75.0;  // Risco na tendência fraca, em % do risco normal
input double InpMaoMediaPct       = 100.0; // Risco na tendência média, em % do risco normal
input double InpMaoFortePct       = 150.0; // Risco na tendência forte, em % do risco normal

input group "Filtro de order block (teste da 1.15, desligado = 1.14)"
input bool   InpFiltroOB          = false; // Não entrar com order block contrário logo à frente
input double InpOBDistATR         = 6.0;   // Distância máxima até o order block contrário, em ATR
input int    InpOBValidade        = 100;   // Velas em que o order block vale, se não for tocado
input double InpOBPernaATR        = 2.0;   // Tamanho mínimo da perna que rompeu o topo/fundo, em ATR
input int    InpOBFractal         = 3;     // Velas de cada lado que confirmam o topo/fundo

input group "Piramidar (1.1)"
input int    InpMaxPosicoes       = 2;     // Máximo de posições ao mesmo tempo (1 = como a 1.0)
input double InpRiscoCamadaPct    = 50.0;  // Risco da posição somada, em % do risco da primeira (100 = igual)
input bool   InpJuntarStops       = false; // Ao somar posição, sobe o stop das antigas até o stop da nova (reprovado no Testador)

input group "Saídas extras (1.1, desligadas = como a 1.0)"
input bool   InpZeroCobreSwap     = false; // Zero a zero cobre o swap já pago (o stop anda a cada vela conforme o swap)
input int    InpDiasMax           = 0;     // Fecha a posição depois de X dias corridos (0 = desliga)
input bool   InpFecharVirada      = false; // Na virada do dia, fecha as posições que ainda correm risco

input group "Travas (0 = desliga)"
input double InpPerdaDiariaPct    = 3.0;   // Perda do dia (% do saldo do início do dia) que fecha tudo e pausa até amanhã
input double InpPerdaSemanalPct   = 0.0;   // Perda da semana (% do saldo do início da semana) que fecha tudo e pausa até segunda
input bool   InpPerdaDiaPatrimonio = false; // Medir a perda do dia sobre o patrimônio do início do dia (inclui posição aberta); desligado = como a 0.10
input bool   InpAvisoLote         = true;  // Avisar na tela quando o lote fica abaixo do mínimo da corretora
input double InpNivelMargemMin    = 300;   // Não abre se o nível de margem ficar abaixo disto (%)
input int    InpSpreadMaxPontos   = 80;    // Não abre com spread acima disto (pontos)
input int    InpNoticiaMinAntes   = 0;     // Não abre X minutos antes de notícia forte do USD
input int    InpNoticiaMinDepois  = 0;     // ... nem X minutos depois
input int    InpHoraInicio        = 0;     // Hora do servidor a partir da qual pode abrir
input int    InpHoraFim           = 24;    // Hora do servidor em que para de abrir
input bool   InpFecharSexta       = false; // Fecha a posição na sexta (o teste NÃO fechava)
input int    InpHoraSexta         = 20;    // Hora do servidor para fechar na sexta
input int    InpTentativas        = 3;     // Tentativas quando a corretora recusa por preço
input ulong  InpMagic             = 20261219; // Número mágico

input group "Painel e registro"
input bool   InpPainel            = true;  // Mostrar painel e botões
input int    InpPainelX           = 10;    // Distância da esquerda (pixels)
input int    InpPainelY           = 25;    // Distância do topo (pixels)
input bool   InpRegistroCSV       = true;  // Gravar cada ação em CSV

#define PFX "BLUE_"
#define VERSAO "1.15"

CTrade   trade;
int      hATR = INVALID_HANDLE;
int      hEMA = INVALID_HANDLE;         // EMA da mão pela força da tendência (1.12)
ENUM_TIMEFRAMES Tempo = PERIOD_H4;   // tempo realmente usado (InpTempo, ou o do gráfico se InpTempo = Atual)
bool     pausaManual = false;
datetime pausaDiaAte = 0;
datetime pausaSemanaAte = 0;
datetime diaVisto = 0;               // dia do servidor já processado (saída por tempo e virada)
int      maxPos = 1;                 // InpMaxPosicoes, ou 1 em conta netting
datetime ultimaVela = 0;
datetime ultimoAvisoLote = 0;
datetime proxNoticia = 0;
string   proxNoticiaNome = "";
datetime ultimaBuscaNoticia = 0;

//+------------------------------------------------------------------+
//| Variáveis globais do terminal                                    |
//+------------------------------------------------------------------+
string NomeGV(string campo) { return(PFX + (string)InpMagic + "_" + _Symbol + "_" + campo); }
void   GVSet(string campo, double v) { GlobalVariableSet(NomeGV(campo), v); }
double GVGet(string campo, double padrao)
{
   if(!GlobalVariableCheck(NomeGV(campo))) return(padrao);
   return(GlobalVariableGet(NomeGV(campo)));
}

//+------------------------------------------------------------------+
//| Registro em CSV                                                  |
//+------------------------------------------------------------------+
void Registrar(string evento, int lado, double lote, double preco, string detalhe)
{
   string ladoTxt = (lado == 0) ? "compra" : (lado == 1 ? "venda" : "-");
   PrintFormat("BlueDragon: %s %s %.2f @ %s %s", evento, ladoTxt, lote, DoubleToString(preco, _Digits), detalhe);
   if(!InpRegistroCSV) return;
   string prefixo = MQLInfoInteger(MQL_TESTER) ? "Testador_BlueDragon_" : "BlueDragon_";
   string nome = "MesaTrading\\" + prefixo + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ".csv";
   int h = FileOpen(nome, FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, ';');
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0)
      FileWrite(h, "horario_servidor", "evento", "lado", "lote", "preco", "saldo", "patrimonio", "detalhe");
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), evento, ladoTxt,
             DoubleToString(lote, 2), DoubleToString(preco, _Digits),
             DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2),
             DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2), detalhe);
   FileClose(h);
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpCanal < 2 || InpATRPeriodo < 2 || InpRiscoPct <= 0 || InpRiscoPct > 5 || InpStopATR <= 0 ||
      InpAlvoRR < 0 || InpZeroAZeroR < 0 || InpTrailATR < 0 || InpTentativas < 1 || InpTentativas > 10 ||
      InpHoraInicio < 0 || InpHoraFim > 24 || InpHoraInicio >= InpHoraFim ||
      InpMaxPosicoes < 1 || InpMaxPosicoes > 5 || InpDiasMax < 0 || InpPerdaSemanalPct < 0 ||
      InpRiscoCamadaPct <= 0 || InpRiscoCamadaPct > 100 || InpTravaR < 0 || InpTravaNivelR < 0 ||
      (InpTravaR > 0 && InpTravaNivelR >= InpTravaR) ||
      (InpFiltroOB && (InpOBDistATR <= 0 || InpOBValidade < 1 || InpOBValidade > 400 || InpOBPernaATR < 0 || InpOBFractal < 1 || InpOBFractal > 20)) ||
      (InpModoMao == MAO_FAIXAS && (InpMaoEMA < 2 || InpMaoLimite2 < InpMaoLimite1 || InpMaoFracaPct <= 0 ||
       InpMaoMediaPct <= 0 || InpMaoFortePct <= 0 || InpMaoFracaPct > 300 || InpMaoMediaPct > 300 || InpMaoFortePct > 300 ||
       InpRiscoPct * MathMax(InpMaoFracaPct, MathMax(InpMaoMediaPct, InpMaoFortePct)) / 100.0 > 5.0)))
   {
      Print("BlueDragon: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   if(InpModoTamanho != TAM_RISCO_PCT && (InpAlvoRR <= 0 || InpAlvoUSD <= 0 || InpAlvoPct <= 0))
   {
      Print("BlueDragon: nos modos de alvo, InpAlvoRR, InpAlvoUSD e InpAlvoPct precisam ser maiores que zero.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   Tempo = (InpTempo == PERIOD_CURRENT) ? (ENUM_TIMEFRAMES)_Period : InpTempo;
   if(InpTempoMinimo != PERIOD_CURRENT && PeriodSeconds(Tempo) < PeriodSeconds(InpTempoMinimo))
   {
      Print("BlueDragon: o tempo do sinal (", EnumToString(Tempo), ") é menor que o mínimo permitido (",
            EnumToString(InpTempoMinimo), "). Use H4 ou mude InpTempoMinimo.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   hATR = iATR(_Symbol, Tempo, InpATRPeriodo);
   if(hATR == INVALID_HANDLE)
   {
      Print("BlueDragon: não consegui criar o ATR.");
      return(INIT_FAILED);
   }
   if(InpModoMao == MAO_FAIXAS)
   {
      hEMA = iMA(_Symbol, Tempo, InpMaoEMA, 0, MODE_EMA, PRICE_CLOSE);
      if(hEMA == INVALID_HANDLE)
      {
         Print("BlueDragon: não consegui criar a EMA da mão.");
         return(INIT_FAILED);
      }
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(20);
   maxPos = InpMaxPosicoes;
   if(maxPos > 1 && AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      maxPos = 1;   // em conta netting as posições se juntam numa só: cada uma não teria seu stop e alvo
      Print("BlueDragon: a conta não é hedge; o robô vai operar com 1 posição por vez (como a 1.0).");
   }
   pausaManual = GVGet("pausa", 0) > 0;
   pausaDiaAte = (datetime)(long)GVGet("pausaDiaAte", 0);
   pausaSemanaAte = (datetime)(long)GVGet("pausaSemanaAte", 0);
   ultimaVela  = iTime(_Symbol, Tempo, 0);   // não entra no meio de uma vela já começada
   diaVisto    = InicioDoDia(TimeCurrent());
   LimparRiscosAntigos();
   Registrar("inicio", -1, 0, 0, "versao " + VERSAO + " posicoes " + (string)maxPos);
   if(InpPainel) CriarPainel();
   EventSetTimer(1);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   if(hEMA != INVALID_HANDLE) IndicatorRelease(hEMA);
   ObjectsDeleteAll(0, PFX);
   ChartRedraw();
}

//+------------------------------------------------------------------+
//| Posição                                                          |
//+------------------------------------------------------------------+
bool MinhaPosicao(ulong ticket)
{
   if(!PositionSelectByTicket(ticket)) return(false);
   return(PositionGetString(POSITION_SYMBOL) == _Symbol &&
          PositionGetInteger(POSITION_MAGIC) == (long)InpMagic);
}

// Devolve o ticket de uma posição do robô (0 = nenhuma) e deixa ela selecionada
ulong MinhaPosicaoAberta()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && MinhaPosicao(tk)) return(tk);
   }
   return(0);
}

// Tickets das posições do robô, da mais antiga para a mais nova. Devolve quantas são.
int MinhasPosicoes(ulong &tks[])
{
   ArrayResize(tks, 0);
   long tempos[];
   ArrayResize(tempos, 0);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk)) continue;
      long t = PositionGetInteger(POSITION_TIME_MSC);
      int n = ArraySize(tks);
      ArrayResize(tks, n + 1);
      ArrayResize(tempos, n + 1);
      int j = n;
      while(j > 0 && tempos[j - 1] > t) { tks[j] = tks[j - 1]; tempos[j] = tempos[j - 1]; j--; }
      tks[j] = tk; tempos[j] = t;
   }
   return(ArraySize(tks));
}

// Lado da posição selecionada: 1 compra, -1 venda
int DirSelecionada() { return((PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1); }

// A posição selecionada já tem o stop na entrada ou além (não corre mais risco de preço)
bool NoZeroSelecionada()
{
   int    dir = DirSelecionada();
   double e   = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl  = PositionGetDouble(POSITION_SL);
   return((sl > 0) && ((dir == 1 && sl >= e) || (dir == -1 && sl <= e)));
}

// Distância original do stop de cada posição, guardada pelo número da posição
string ChaveRisco(long posId) { return("r" + (string)posId); }

double RiscoSelecionada()
{
   double r = GVGet(ChaveRisco(PositionGetInteger(POSITION_IDENTIFIER)), 0.0);
   if(r > 0) return(r);
   double e  = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl = PositionGetDouble(POSITION_SL);
   int   dir = DirSelecionada();
   if(sl > 0 && (e - sl) * dir > 0) return((e - sl) * dir);   // stop ainda no lugar original
   return(GVGet("risco", 0.0));                                // posição aberta pela 1.0
}

// Apaga as distâncias guardadas de posições que já fecharam
void LimparRiscosAntigos()
{
   string pre = NomeGV("r");
   for(int i = GlobalVariablesTotal() - 1; i >= 0; i--)
   {
      string nome = GlobalVariableName(i);
      if(StringFind(nome, pre) != 0) continue;
      long id = StringToInteger(StringSubstr(nome, StringLen(pre)));
      if(id <= 0) continue;
      bool aberta = false;
      for(int k = PositionsTotal() - 1; k >= 0 && !aberta; k--)
      {
         ulong tk = PositionGetTicket(k);
         if(tk > 0 && PositionGetInteger(POSITION_IDENTIFIER) == id) aberta = true;
      }
      if(!aberta) GlobalVariableDel(nome);
   }
}

double ValorPorPreco()
{
   double tickValor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0) return(0.0);
   return(tickValor / tickTam);
}

// "; resultado X; swap Y; comissao Z; pos N" de um negócio, para o registro
string InfoNegocio(ulong deal)
{
   if(deal == 0 || !HistoryDealSelect(deal)) return("");
   return("; resultado " + DoubleToString(HistoryDealGetDouble(deal, DEAL_PROFIT), 2) +
          "; swap " + DoubleToString(HistoryDealGetDouble(deal, DEAL_SWAP), 2) +
          "; comissao " + DoubleToString(HistoryDealGetDouble(deal, DEAL_COMMISSION), 2) +
          "; pos " + (string)HistoryDealGetInteger(deal, DEAL_POSITION_ID));
}

bool RecusaPorPreco(uint rc)
{
   return(rc == TRADE_RETCODE_REQUOTE || rc == TRADE_RETCODE_PRICE_CHANGED ||
          rc == TRADE_RETCODE_PRICE_OFF || rc == TRADE_RETCODE_TIMEOUT ||
          rc == TRADE_RETCODE_CONNECTION);
}

bool FecharPosicao(ulong tk, string motivo)
{
   if(!MinhaPosicao(tk)) return(false);
   int lado = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 0 : 1;
   double vol = PositionGetDouble(POSITION_VOLUME);
   long posId = PositionGetInteger(POSITION_IDENTIFIER);
   bool ok = false;
   for(int t = 0; t < InpTentativas && !ok; t++)
   {
      ok = trade.PositionClose(tk);
      if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
      if(!ok) Sleep(300);
   }
   if(ok)
   {
      string info = InfoNegocio(trade.ResultDeal());
      if(info == "") info = "; pos " + (string)posId;
      Registrar("fechou", lado, vol, trade.ResultPrice(), motivo + info);
      GlobalVariableDel(NomeGV(ChaveRisco(posId)));
   }
   else Registrar("falha_fechar", lado, vol, 0, motivo + ": " + trade.ResultRetcodeDescription() + "; pos " + (string)posId);
   return(ok);
}

void FecharTudo(string motivo)
{
   ulong tks[];
   int n = MinhasPosicoes(tks);
   for(int i = 0; i < n; i++) FecharPosicao(tks[i], motivo);
}

bool MudarStop(ulong tk, double novoSL, string motivo)
{
   if(!PositionSelectByTicket(tk)) return(false);
   double tp = PositionGetDouble(POSITION_TP);
   int    dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   double atual = (dir == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double minimo = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   novoSL = NormalizeDouble(novoSL, _Digits);
   // a corretora recusa stop do lado errado do preço ou perto demais: tenta de novo na próxima vela
   if((atual - novoSL) * dir <= minimo)
   {
      Registrar("stop_adiado", dir == 1 ? 0 : 1, 0, novoSL, motivo + ": preço voltou para perto do novo stop; pos " +
                (string)PositionGetInteger(POSITION_IDENTIFIER));
      return(false);
   }
   if(!trade.PositionModify(tk, novoSL, tp))
   {
      Registrar("falha_stop", -1, 0, novoSL, trade.ResultRetcodeDescription() + "; pos " + (string)PositionGetInteger(POSITION_IDENTIFIER));
      return(false);
   }
   if(!PositionSelectByTicket(tk)) return(true);
   int lado = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 0 : 1;
   Registrar("stop", lado, PositionGetDouble(POSITION_VOLUME), novoSL,
             motivo + "; pos " + (string)PositionGetInteger(POSITION_IDENTIFIER));
   return(true);
}

//+------------------------------------------------------------------+
//| Cálculos                                                         |
//+------------------------------------------------------------------+
double Buffer(int handle, int shift)
{
   double b[];
   if(CopyBuffer(handle, 0, shift, 1, b) != 1) return(0.0);
   return(b[0]);
}

double AjustarLote(double lote)
{
   double passo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(passo <= 0) passo = 0.01;
   return(MathFloor(lote / passo + 1e-9) * passo);
}

// Quanto o stop pode custar, em dinheiro, conforme o modo de tamanho
double RiscoEmDinheiro()
{
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE);
   if(InpModoTamanho == TAM_ALVO_USD && InpAlvoRR > 0) return(InpAlvoUSD / InpAlvoRR);
   if(InpModoTamanho == TAM_ALVO_PCT && InpAlvoRR > 0) return(saldo * InpAlvoPct / 100.0 / InpAlvoRR);
   return(saldo * InpRiscoPct / 100.0);
}

double LotePeloRisco(double distStop)
{
   double tickValor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0 || distStop <= 0) return(0.0);
   double risco = RiscoEmDinheiro();
   return(risco / (distStop * tickValor / tickTam));
}

// Máxima e mínima das InpCanal velas antes da última vela fechada
bool Canal(double &maxima, double &minima)
{
   double hi[], lo[];
   if(CopyHigh(_Symbol, Tempo, 2, InpCanal, hi) != InpCanal) return(false);
   if(CopyLow(_Symbol, Tempo, 2, InpCanal, lo) != InpCanal) return(false);
   maxima = hi[0]; minima = lo[0];
   for(int i = 1; i < InpCanal; i++)
   {
      if(hi[i] > maxima) maxima = hi[i];
      if(lo[i] < minima) minima = lo[i];
   }
   return(true);
}

double FechamentoAnterior()
{
   double c[];
   if(CopyClose(_Symbol, Tempo, 1, 1, c) != 1) return(0.0);
   return(c[0]);
}

datetime InicioDoDia(datetime t) { return(t - (t % 86400)); }

// Patrimônio no primeiro tick do dia (hora do servidor); guardado para sobreviver a reinício do robô
double PatrimonioInicioDia()
{
   datetime dia = InicioDoDia(TimeCurrent());
   if((datetime)(long)GVGet("diaRef", 0) != dia)
   {
      GVSet("diaRef", (double)dia);
      GVSet("eqDia", AccountInfoDouble(ACCOUNT_EQUITY));
   }
   return(GVGet("eqDia", AccountInfoDouble(ACCOUNT_EQUITY)));
}

datetime InicioDaSemana(datetime t)
{
   MqlDateTime d;
   TimeToStruct(t, d);
   return(InicioDoDia(t) - ((d.day_of_week + 6) % 7) * 86400);   // segunda-feira 00:00 do servidor
}

// Resultado do robô desde 'inicio' (fechado + todas as posições abertas) e o saldo naquele momento
double ResultadoDesde(datetime inicio, double &saldoInicio)
{
   double fechado = 0.0;
   if(HistorySelect(inicio, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
         fechado += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) +
                    HistoryDealGetDouble(d, DEAL_COMMISSION);
      }
   }
   double flut = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk)) continue;
      flut += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   saldoInicio = AccountInfoDouble(ACCOUNT_BALANCE) - fechado;
   return(fechado + flut);
}

double ResultadoDia(double &saldoInicioDia) { return(ResultadoDesde(InicioDoDia(TimeCurrent()), saldoInicioDia)); }

//+------------------------------------------------------------------+
//| Notícias de alto impacto do USD (calendário do MT5)              |
//+------------------------------------------------------------------+
void AtualizarNoticias()
{
   if(InpNoticiaMinAntes <= 0 && InpNoticiaMinDepois <= 0) return;
   if(MQLInfoInteger(MQL_TESTER)) return;
   if(TimeCurrent() - ultimaBuscaNoticia < 300) return;
   ultimaBuscaNoticia = TimeCurrent();
   proxNoticia = 0;
   proxNoticiaNome = "";
   MqlCalendarValue vals[];
   datetime de = TimeTradeServer() - InpNoticiaMinDepois * 60;
   int n = CalendarValueHistory(vals, de, de + 2 * 86400, NULL, "USD");
   for(int i = 0; i < n; i++)
   {
      MqlCalendarEvent ev;
      if(!CalendarEventById(vals[i].event_id, ev)) continue;
      if(ev.importance != CALENDAR_IMPORTANCE_HIGH) continue;
      if(proxNoticia == 0 || vals[i].time < proxNoticia)
      {
         proxNoticia = vals[i].time;
         proxNoticiaNome = ev.name;
      }
   }
}

bool PertoDeNoticia()
{
   if(proxNoticia == 0) return(false);
   datetime agora = TimeTradeServer();
   return(agora >= proxNoticia - InpNoticiaMinAntes * 60 && agora <= proxNoticia + InpNoticiaMinDepois * 60);
}

string MotivoPausa()
{
   if(pausaManual) return("pausado no botão");
   if(pausaDiaAte > TimeCurrent()) return("perda diária atingida");
   if(pausaSemanaAte > TimeCurrent()) return("perda semanal atingida");
   if(PertoDeNoticia()) return("perto de notícia");
   return("");
}

//+------------------------------------------------------------------+
//| Entrada                                                          |
//+------------------------------------------------------------------+
bool MargemOk(int lado, double lote, string &motivo)
{
   double preco = (lado == 0) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double margem = 0.0;
   if(!OrderCalcMargin(lado == 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lote, preco, margem))
   {
      motivo = "não consegui calcular a margem";
      return(false);
   }
   if(margem > AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   {
      motivo = "margem livre insuficiente";
      return(false);
   }
   if(InpNivelMargemMin > 0)
   {
      double usada = AccountInfoDouble(ACCOUNT_MARGIN) + margem;
      if(usada > 0 && AccountInfoDouble(ACCOUNT_EQUITY) / usada * 100.0 < InpNivelMargemMin)
      {
         motivo = "nível de margem ficaria abaixo do mínimo";
         return(false);
      }
   }
   return(true);
}

void AvisarSemLote(int lado, double dist)
{
   double vMin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   string det = "lote calculado " + DoubleToString(LotePeloRisco(dist), 4) + " abaixo do mínimo " + DoubleToString(vMin, 2);
   if(tv > 0 && ts > 0)
      det += StringFormat("; o lote mínimo arrisca %.2f %s por operação", vMin * dist * tv / ts, AccountInfoString(ACCOUNT_CURRENCY));
   Registrar("sem_lote", lado, 0, 0, det);
   if(InpAvisoLote && !MQLInfoInteger(MQL_TESTER) && TimeCurrent() - ultimoAvisoLote > 3600)
   {
      ultimoAvisoLote = TimeCurrent();
      Alert("BlueDragon: sinal ignorado, ", det);
   }
}

// camada: 1 = primeira posição; 2 em diante = posição somada (todas as outras já no zero a zero)
void TentarEntrar(int lado, double atr, int camada)
{
   if(lado == 0 && !InpCompras) return;
   if(lado == 1 && !InpVendas)  return;
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(t.hour < InpHoraInicio || t.hour >= InpHoraFim) return;
   if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if(InpSpreadMaxPontos > 0 && ask - bid > InpSpreadMaxPontos * _Point)
   {
      Registrar("sem_entrada", lado, 0, 0, "spread alto");
      return;
   }
   if(InpFiltroOB)
   {
      double distOB = 0.0;
      int achou = OrderBlockAFrente(lado, atr, distOB);
      if(achou != 0)
      {
         Registrar("sem_entrada", lado, 0, 0, (achou < 0) ? "order block sem dados"
                   : StringFormat("order block contrario a %.2f ATR; camada %d", distOB, camada));
         return;
      }
   }
   double dist = InpStopATR * atr;
   double entrada = (lado == 0) ? ask : bid;
   double sl = (lado == 0) ? entrada - dist : entrada + dist;
   double tp = 0.0;
   if(InpAlvoRR > 0) tp = (lado == 0) ? entrada + InpAlvoRR * dist : entrada - InpAlvoRR * dist;

   if(InpModoTamanho != TAM_RISCO_PCT && RiscoEmDinheiro() > AccountInfoDouble(ACCOUNT_BALANCE) * 0.05)
   {
      Registrar("bloqueada", lado, 0, 0, "o alvo escolhido pede risco acima de 5% do saldo no stop");
      return;
   }
   double fator = (camada > 1) ? InpRiscoCamadaPct / 100.0 : 1.0;   // posição somada arrisca menos
   double forca = 0.0;
   double mao = MaoPct(lado, atr, forca);                              // 1.12: mão pela força da tendência
   if(mao <= 0)
   {
      Registrar("sem_entrada", lado, 0, 0, "EMA da mão sem dados");
      return;
   }
   fator *= mao / 100.0;
   double lote = AjustarLote(LotePeloRisco(dist) * fator);
   double maxV = MathMin(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), InpLoteMaxOrdem);
   if(lote > maxV) lote = AjustarLote(maxV);
   if(lote < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
   {
      AvisarSemLote(lado, dist);
      return;
   }
   string motivo = "";
   if(!MargemOk(lado, lote, motivo))
   {
      Registrar("bloqueada", lado, lote, 0, motivo);
      return;
   }
   bool ok = false;
   for(int k = 0; k < InpTentativas && !ok; k++)
   {
      ok = (lado == 0) ? trade.Buy(lote, _Symbol, 0.0, NormalizeDouble(sl, _Digits), NormalizeDouble(tp, _Digits), "BlueDragon")
                       : trade.Sell(lote, _Symbol, 0.0, NormalizeDouble(sl, _Digits), NormalizeDouble(tp, _Digits), "BlueDragon");
      if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
      if(!ok) Sleep(300);
   }
   if(ok)
   {
      // número da posição: o do negócio de entrada (igual ao da ordem que abriu, na regra do MT5)
      long   posId = (long)trade.ResultOrder();
      double comissao = 0.0;
      ulong  deal = trade.ResultDeal();
      if(deal > 0 && HistoryDealSelect(deal))
      {
         posId = HistoryDealGetInteger(deal, DEAL_POSITION_ID);
         comissao = HistoryDealGetDouble(deal, DEAL_COMMISSION);
      }
      GVSet(ChaveRisco(posId), dist);   // distância original do stop, usada no zero a zero
      Registrar("entrada", lado, lote, trade.ResultPrice(),
                StringFormat("stop %s alvo %s risco %.2f", DoubleToString(sl, _Digits), DoubleToString(tp, _Digits), dist) +
                "; camada " + (string)camada + "/" + (string)maxPos + (camada > 1 ? StringFormat(" risco %.0f%%", InpRiscoCamadaPct) : "") + "; comissao " + DoubleToString(comissao, 2) +
                (InpModoMao == MAO_FAIXAS ? StringFormat("; mao %.0f%% forca %.2f ATR", mao, forca) : "") +
                "; pos " + (string)posId);
      if(camada > 1 && InpJuntarStops) JuntarStops(lado == 0 ? 1 : -1, NormalizeDouble(sl, _Digits), posId);
   }
   else Registrar("recusada", lado, lote, 0, trade.ResultRetcodeDescription());
}

// Mão da 1.12: % do risco normal conforme a força da tendência na última vela fechada.
// forca = (fechamento - EMA) / ATR, positivo a favor da operação. Devolve 0 se a EMA não tiver dados.
double MaoPct(int lado, double atr, double &forca)
{
   forca = 0.0;
   if(InpModoMao != MAO_FAIXAS) return(100.0);
   double ema = Buffer(hEMA, 1);
   double c = FechamentoAnterior();
   if(ema <= 0 || c <= 0 || atr <= 0) return(0.0);
   forca = (c - ema) / atr * (lado == 0 ? 1.0 : -1.0);
   if(forca < InpMaoLimite1) return(InpMaoFracaPct);
   if(forca < InpMaoLimite2) return(InpMaoMediaPct);
   return(InpMaoFortePct);
}

// Distância (em ATR) do fechamento da última vela até o order block contrário mais perto à frente; -1 se não houver.
// Recebe as velas fechadas da mais antiga para a mais nova, com os preços já virados para que o OB contrário
// seja sempre "de alta" (compra: preços x -1). Mesma regra "bos" de tools/pesquisa_orderblock.py.
double DistanciaOB(const double &o[], const double &h[], const double &l[], const double &c[], int n,
                   int fractal, double pernaATR, int validade, int periodoATR, double atrSinal)
{
   double melhor = -1.0;
   int topo = -1;                       // vela do último topo confirmado ainda não rompido
   bool usado[];
   ArrayResize(usado, n);
   for(int i = 0; i < n; i++) usado[i] = false;
   int inicio = periodoATR + 2 * fractal + 2;
   for(int t = inicio; t < n; t++)
   {
      int j = t - fractal - 1;
      bool pico = true;
      for(int q = j - fractal; q <= j + fractal; q++) if(h[q] > h[j]) pico = false;
      if(pico) topo = j;
      if(topo < 0 || c[t] <= h[topo]) continue;
      int g = topo;                     // fundo da perna
      for(int q = topo; q <= t; q++) if(l[q] < l[g]) g = q;
      topo = -1;
      double soma = 0.0;
      for(int q = t - periodoATR + 1; q <= t; q++)
         soma += MathMax(h[q] - l[q], MathMax(MathAbs(h[q] - c[q - 1]), MathAbs(l[q] - c[q - 1])));
      if(soma <= 0 || c[t] - l[g] < pernaATR * soma / periodoATR) continue;
      int ob = -1;
      for(int q = g; q > g - 10 && q > 0; q--) if(c[q] < o[q]) { ob = q; break; }
      if(ob < 0 || ob == t || usado[ob]) continue;
      usado[ob] = true;
      if(c[t] <= h[ob] || n - 1 - t >= validade) continue;
      bool tocado = false;
      for(int q = t + 1; q < n && !tocado; q++) if(l[q] <= h[ob]) tocado = true;
      if(tocado || c[n - 1] < h[ob]) continue;
      double d = (c[n - 1] - h[ob]) / atrSinal;
      if(melhor < 0 || d < melhor) melhor = d;
   }
   return(melhor);
}

// 1 = há order block contrário dentro da distância; 0 = não há; -1 = faltam velas
int OrderBlockAFrente(int lado, double atr, double &distATR)
{
   distATR = 0.0;
   double o[], h[], l[], c[];
   int n = InpOBValidade + 500;         // folga para achar os topos e fundos anteriores
   if(CopyOpen(_Symbol, Tempo, 1, n, o) != n || CopyHigh(_Symbol, Tempo, 1, n, h) != n ||
      CopyLow(_Symbol, Tempo, 1, n, l) != n || CopyClose(_Symbol, Tempo, 1, n, c) != n || atr <= 0) return(-1);
   if(lado == 0)
      for(int i = 0; i < n; i++)        // compra: o contrário é o de baixa, então vira os preços
      {
         double maxima = h[i];
         o[i] = -o[i]; c[i] = -c[i]; h[i] = -l[i]; l[i] = -maxima;
      }
   distATR = DistanciaOB(o, h, l, c, n, InpOBFractal, InpOBPernaATR, InpOBValidade, InpATRPeriodo, atr);
   return((distATR >= 0 && distATR <= InpOBDistATR) ? 1 : 0);
}

// Sobe (compra) ou desce (venda) o stop das posições antigas do mesmo lado até o stop da posição nova
void JuntarStops(int dir, double slNovo, long posNova)
{
   ulong tks[];
   int n = MinhasPosicoes(tks);
   for(int i = 0; i < n; i++)
   {
      if(!PositionSelectByTicket(tks[i])) continue;
      if(PositionGetInteger(POSITION_IDENTIFIER) == posNova) continue;
      if(DirSelecionada() != dir) continue;
      double sl = PositionGetDouble(POSITION_SL);
      if((slNovo - sl) * dir > _Point) MudarStop(tks[i], slNovo, "juntar stops");
   }
}

// Pode abrir no lado pedido? Sem posição: sim. Com posição: só no mesmo lado, todas no zero a zero e abaixo do máximo.
// Devolve a camada da nova posição (0 = não pode).
int CamadaPermitida(int dir)
{
   ulong tks[];
   int n = MinhasPosicoes(tks);
   if(n == 0) return(1);
   if(n >= maxPos) return(0);
   for(int i = 0; i < n; i++)
   {
      if(!PositionSelectByTicket(tks[i])) return(0);
      if(DirSelecionada() != dir) return(0);
      if(!NoZeroSelecionada()) return(0);
   }
   return(n + 1);
}

//+------------------------------------------------------------------+
//| Gestão da posição na virada da vela: zero a zero e stop móvel    |
//+------------------------------------------------------------------+
void GerirPosicao(ulong tk, double atr)
{
   if(!PositionSelectByTicket(tk)) return;
   int    dir   = DirSelecionada();
   double e     = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl    = PositionGetDouble(POSITION_SL);
   double risco = RiscoSelecionada();
   double c = FechamentoAnterior();
   if(c <= 0) return;

   // folga do zero a zero: custo + (opcional) swap já pago, convertido em preço
   double folga = InpFolgaPontos * _Point;
   if(InpZeroCobreSwap)
   {
      double swap = PositionGetDouble(POSITION_SWAP);
      double vol  = PositionGetDouble(POSITION_VOLUME);
      double vpp  = ValorPorPreco();
      if(swap < 0 && vol > 0 && vpp > 0) folga += -swap / (vol * vpp);
   }
   bool noZero = NoZeroSelecionada();

   if(InpZeroAZeroR > 0 && !noZero && risco > 0 && (c - e) * dir >= InpZeroAZeroR * risco)
   {
      if(MudarStop(tk, e + dir * folga, "zero a zero")) noZero = true;
   }
   else if(InpZeroCobreSwap && noZero)
   {
      double novo = NormalizeDouble(e + dir * folga, _Digits);
      if((novo - sl) * dir > _Point) MudarStop(tk, novo, "zero a zero cobre swap");
   }
   // Trava de lucro (1.11): segundo degrau depois do zero a zero
   if(InpTravaR > 0 && noZero && risco > 0 && (c - e) * dir >= InpTravaR * risco)
   {
      double novo = NormalizeDouble(e + dir * InpTravaNivelR * risco, _Digits);
      if(PositionSelectByTicket(tk)) sl = PositionGetDouble(POSITION_SL);
      if((novo - sl) * dir > _Point) MudarStop(tk, novo, "trava de lucro");
   }
   if(InpTrailATR > 0 && noZero && atr > 0)
   {
      double novo = c - dir * InpTrailATR * atr;
      if(PositionSelectByTicket(tk)) sl = PositionGetDouble(POSITION_SL);
      if((dir == 1 && novo > sl + _Point) || (dir == -1 && novo < sl - _Point))
         MudarStop(tk, novo, "stop móvel");
   }
}

// Na virada do dia do servidor: saída por tempo e fechamento de quem ainda corre risco (opcionais)
void ViradaDoDia()
{
   datetime hoje = InicioDoDia(TimeCurrent());
   if(hoje == diaVisto) return;
   diaVisto = hoje;
   if(InpDiasMax <= 0 && !InpFecharVirada) return;
   ulong tks[];
   int n = MinhasPosicoes(tks);
   for(int i = 0; i < n; i++)
   {
      if(!PositionSelectByTicket(tks[i])) continue;
      int dias = (int)((hoje - InicioDoDia((datetime)PositionGetInteger(POSITION_TIME))) / 86400);
      if(InpDiasMax > 0 && dias >= InpDiasMax) FecharPosicao(tks[i], "tempo: " + (string)dias + " dias");
      else if(InpFecharVirada && !NoZeroSelecionada()) FecharPosicao(tks[i], "virada do dia");
   }
}

//+------------------------------------------------------------------+
void OnTick()
{
   AtualizarNoticias();

   // Perda diária
   if(InpPerdaDiariaPct > 0 && pausaDiaAte <= TimeCurrent())
   {
      double saldoIni;
      double res = ResultadoDia(saldoIni);
      if(InpPerdaDiaPatrimonio)
      {
         saldoIni = PatrimonioInicioDia();
         res = AccountInfoDouble(ACCOUNT_EQUITY) - saldoIni;
      }
      if(saldoIni > 0 && res <= -saldoIni * InpPerdaDiariaPct / 100.0)
      {
         FecharTudo("perda diária");
         pausaDiaAte = InicioDoDia(TimeCurrent()) + 86400;
         GVSet("pausaDiaAte", (double)pausaDiaAte);
      }
   }
   // Perda semanal (opcional)
   if(InpPerdaSemanalPct > 0 && pausaSemanaAte <= TimeCurrent())
   {
      double saldoSem;
      double res = ResultadoDesde(InicioDaSemana(TimeCurrent()), saldoSem);
      if(saldoSem > 0 && res <= -saldoSem * InpPerdaSemanalPct / 100.0)
      {
         FecharTudo("perda semanal");
         pausaSemanaAte = InicioDaSemana(TimeCurrent()) + 7 * 86400;
         GVSet("pausaSemanaAte", (double)pausaSemanaAte);
         Registrar("perda_semana", -1, 0, 0, StringFormat("resultado da semana %.2f", res));
      }
   }

   // Sexta-feira (opcional)
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta && MinhaPosicaoAberta() > 0)
      FecharTudo("fechamento de sexta");

   // Virada do dia: saída por tempo e de quem corre risco (opcionais), antes da gestão da vela
   ViradaDoDia();

   // Tudo o mais só na virada da vela do sinal
   datetime vela = iTime(_Symbol, Tempo, 0);
   if(vela == 0 || vela == ultimaVela) { if(InpPainel) AtualizarPainel(); return; }
   ultimaVela = vela;

   double atr = Buffer(hATR, 1);
   ulong tks[];
   int n = MinhasPosicoes(tks);
   for(int i = 0; i < n; i++) GerirPosicao(tks[i], atr);   // zero a zero antes de decidir se pode somar

   if(MotivoPausa() == "" && atr > 0)
   {
      double maxima, minima;
      double c = FechamentoAnterior();
      if(c > 0 && Canal(maxima, minima))
      {
         int lado = (c > maxima) ? 0 : ((c < minima) ? 1 : -1);
         if(lado >= 0)
         {
            int camada = CamadaPermitida(lado == 0 ? 1 : -1);
            if(camada > 0) TentarEntrar(lado, atr, camada);
         }
      }
   }
   if(InpPainel) AtualizarPainel();
}

// Registra saídas feitas pelo servidor (alvo, stop, stop-out) e apaga a distância guardada da posição
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   if(HistoryDealGetString(trans.deal, DEAL_SYMBOL) != _Symbol) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;
   long posId = HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID);
   long motivo = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   if(motivo == DEAL_REASON_TP || motivo == DEAL_REASON_SL || motivo == DEAL_REASON_SO)
   {
      int lado = (HistoryDealGetInteger(trans.deal, DEAL_TYPE) == DEAL_TYPE_SELL) ? 0 : 1;
      string txt = (motivo == DEAL_REASON_TP) ? "alvo" : (motivo == DEAL_REASON_SL ? "stop" : "STOP-OUT da corretora");
      Registrar("fechou", lado, HistoryDealGetDouble(trans.deal, DEAL_VOLUME), HistoryDealGetDouble(trans.deal, DEAL_PRICE),
                txt + InfoNegocio(trans.deal));
   }
   GlobalVariableDel(NomeGV(ChaveRisco(posId)));
}

//+------------------------------------------------------------------+
//| Painel e botões                                                  |
//+------------------------------------------------------------------+
#define LINHAS 8
#define LARGURA 560
int painelAlt = 16, painelLarg = LARGURA;     // medidos com a fonte real (1.13)

// mede o texto com a fonte do painel; devolve a largura em pixels (0 se não conseguir)
int MedirTexto(string fonte, int tam, string texto, int &alt)
{
   uint w = 0, h = 0;
   TextSetFont(fonte, -tam * 10);
   if(!TextGetSize(texto, w, h)) { alt = 0; return 0; }
   alt = (int)h;
   return (int)w;
}

void Rotulo(string nome, int x, int y, string texto, color cor)
{
   if(ObjectFind(0, nome) < 0)
   {
      ObjectCreate(0, nome, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, nome, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, nome, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, nome, OBJPROP_HIDDEN, true);
      ObjectSetString(0, nome, OBJPROP_FONT, "Consolas");
      ObjectSetInteger(0, nome, OBJPROP_FONTSIZE, 9);
   }
   ObjectSetInteger(0, nome, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, nome, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, nome, OBJPROP_COLOR, cor);
   ObjectSetString(0, nome, OBJPROP_TEXT, texto);
   int h = 0, w = MedirTexto("Consolas", 9, texto, h);
   painelLarg = MathMax(painelLarg, (int)MathMax(w * 1.08, StringLen(texto) * 7.5) + 24);
}

void Botao(string nome, int x, int y, int w, string texto, color fundo)
{
   if(ObjectFind(0, nome) < 0)
   {
      ObjectCreate(0, nome, OBJ_BUTTON, 0, 0, 0);
      ObjectSetInteger(0, nome, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, nome, OBJPROP_YSIZE, 22);
      ObjectSetInteger(0, nome, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, nome, OBJPROP_HIDDEN, true);
      ObjectSetString(0, nome, OBJPROP_FONT, "Arial");
      ObjectSetInteger(0, nome, OBJPROP_FONTSIZE, 9);
      ObjectSetInteger(0, nome, OBJPROP_COLOR, clrWhite);
   }
   ObjectSetInteger(0, nome, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, nome, OBJPROP_YDISTANCE, y);
   int h = 0, wt = MedirTexto("Arial", 9, texto, h);
   ObjectSetInteger(0, nome, OBJPROP_XSIZE, MathMax(w, wt + 24));
   ObjectSetInteger(0, nome, OBJPROP_YSIZE, MathMax(22, h + 10));
   ObjectSetInteger(0, nome, OBJPROP_BGCOLOR, fundo);
   ObjectSetString(0, nome, OBJPROP_TEXT, texto);
}

void CriarPainel()
{
   string fundo = PFX + "fundo";
   if(ObjectFind(0, fundo) < 0)
   {
      ObjectCreate(0, fundo, OBJ_RECTANGLE_LABEL, 0, 0, 0);
      ObjectSetInteger(0, fundo, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(0, fundo, OBJPROP_XDISTANCE, InpPainelX);
      ObjectSetInteger(0, fundo, OBJPROP_YDISTANCE, InpPainelY);
      ObjectSetInteger(0, fundo, OBJPROP_XSIZE, LARGURA);
      ObjectSetInteger(0, fundo, OBJPROP_YSIZE, 16 * LINHAS + 44);
      ObjectSetInteger(0, fundo, OBJPROP_BGCOLOR, C'18,30,52');
      ObjectSetInteger(0, fundo, OBJPROP_BORDER_TYPE, BORDER_FLAT);
      ObjectSetInteger(0, fundo, OBJPROP_COLOR, C'60,90,140');
      ObjectSetInteger(0, fundo, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, fundo, OBJPROP_HIDDEN, true);
   }
   AtualizarPainel();
}

string NomeTempo()
{
   string s = EnumToString(Tempo);
   StringReplace(s, "PERIOD_", "");
   return(s);
}

void AtualizarPainel()
{
   if(!InpPainel) return;
   if(MQLInfoInteger(MQL_TESTER) && !MQLInfoInteger(MQL_VISUAL_MODE)) return;
   static uint ultimo = 0;
   if(GetTickCount() - ultimo < 500) return;
   ultimo = GetTickCount();

   int x = InpPainelX + 8, y = InpPainelY + 6;
   int ha = 0; MedirTexto("Consolas", 9, "ÁgjyPq|", ha);
   painelAlt = MathMax(16, (int)MathCeil(ha * 1.3));
   int L = painelAlt;
   string moeda = AccountInfoString(ACCOUNT_CURRENCY);
   string motivo = MotivoPausa();
   Rotulo(PFX + "l0", x, y, "BlueDragon " + VERSAO + "  |  " + NomeTempo() + " canal " + (string)InpCanal +
          "  |  até " + (string)maxPos + (maxPos > 1 ? " posições" : " posição") +
          "  |  " + (motivo == "" ? "OPERANDO" : "PAUSADO (" + motivo + ")"), motivo == "" ? clrDeepSkyBlue : clrOrange);

   // Posições: resumo, a mais nova em detalhe e quanto os stops perdem ou travam
   ulong tks[];
   int n = MinhasPosicoes(tks);
   double vpp = ValorPorPreco();
   double lotes = 0.0, aberto = 0.0, noStop = 0.0;
   int dir = 0, noZeroN = 0;
   for(int i = 0; i < n; i++)
   {
      if(!PositionSelectByTicket(tks[i])) continue;
      dir = DirSelecionada();
      double vol = PositionGetDouble(POSITION_VOLUME);
      double e = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      lotes  += vol;
      aberto += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      if(sl > 0 && vpp > 0) noStop += (sl - e) * dir * vol * vpp + PositionGetDouble(POSITION_SWAP);
      if(NoZeroSelecionada()) noZeroN++;
   }
   string resumo = "Posições: nenhuma";
   if(n > 0)
      resumo = StringFormat("Posições: %d %s, %.2f lote no total, %d no zero a zero  |  resultado aberto %+.2f %s",
                            n, dir == 1 ? "COMPRA" : "VENDA", lotes, noZeroN, aberto, moeda);
   Rotulo(PFX + "l1", x, y + 1 * L, resumo, n > 0 ? clrWhite : clrSilver);

   string det = " ";
   if(n > 0 && PositionSelectByTicket(tks[n - 1]))
   {
      int    d   = DirSelecionada();
      double e   = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl  = PositionGetDouble(POSITION_SL);
      double tp  = PositionGetDouble(POSITION_TP);
      double r   = RiscoSelecionada();
      double atual = (d == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double emR = (r > 0) ? (atual - e) * d / r : 0.0;
      det = StringFormat("Mais nova: %.2f lote  entrada %s  stop %s  alvo %s  agora %+.2fR%s",
                         PositionGetDouble(POSITION_VOLUME), DoubleToString(e, _Digits), DoubleToString(sl, _Digits),
                         DoubleToString(tp, _Digits), emR, NoZeroSelecionada() ? "  (no zero)" : "");
   }
   Rotulo(PFX + "l2", x, y + 2 * L, det, clrWhite);

   double maxima, minima;
   string canal = "Canal: carregando";
   if(Canal(maxima, minima))
      canal = "Compra se fechar acima de " + DoubleToString(maxima, _Digits) +
              "  |  Venda se fechar abaixo de " + DoubleToString(minima, _Digits);
   Rotulo(PFX + "l3", x, y + 3 * L, canal, clrSilver);

   double saldoIni, saldoSem;
   double resDia = ResultadoDia(saldoIni);
   double resSem = ResultadoDesde(InicioDaSemana(TimeCurrent()), saldoSem);
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double margem = AccountInfoDouble(ACCOUNT_MARGIN);
   Rotulo(PFX + "l4", x, y + 4 * L, StringFormat("Hoje: %+.2f %s  |  Semana: %+.2f %s  |  Nível de margem: %s",
                                              resDia, moeda, resSem, moeda,
                                              margem > 0 ? DoubleToString(eq / margem * 100.0, 0) + "%" : "-"),
          resDia >= 0 ? clrWhite : clrTomato);
   double rd = RiscoEmDinheiro();
   string stops = (n == 0) ? "" : (noStop >= 0 ? StringFormat("  |  Se todos os stops baterem: trava %+.2f", noStop)
                                              : StringFormat("  |  Se todos os stops baterem: %+.2f", noStop));
   string rcam = (maxPos > 1 && InpRiscoCamadaPct < 100) ? StringFormat(" (somada: %.0f%%)", InpRiscoCamadaPct) : "";
   if(InpModoMao == MAO_FAIXAS)
      rcam += StringFormat("  |  Mão: %.0f/%.0f/%.0f%% (EMA%d, %.1f e %.1f ATR)", InpMaoFracaPct, InpMaoMediaPct, InpMaoFortePct,
                           InpMaoEMA, InpMaoLimite1, InpMaoLimite2);
   Rotulo(PFX + "l5", x, y + 5 * L, StringFormat("Risco por operação: %.2f%% = %.2f %s", saldo > 0 ? rd / saldo * 100.0 : InpRiscoPct, rd, moeda) + rcam + stops,
          noStop < 0 ? clrKhaki : clrSilver);
   Rotulo(PFX + "l6", x, y + 6 * L, StringFormat("Saldo %.2f  Patrimônio %.2f  Spread %d pts  ATR %s",
                                              saldo, eq, (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD),
                                              DoubleToString(Buffer(hATR, 1), _Digits)), clrSilver);
   string noticia = "Notícias: filtro desligado";
   if(InpNoticiaMinAntes > 0 || InpNoticiaMinDepois > 0)
   {
      if(MQLInfoInteger(MQL_TESTER)) noticia = "Notícias: calendário indisponível no Testador";
      else if(proxNoticia > 0) noticia = "Próxima notícia forte USD: " + TimeToString(proxNoticia, TIME_DATE | TIME_MINUTES) +
                                         " " + StringSubstr(proxNoticiaNome, 0, 40);
      else noticia = "Notícias: nenhuma forte do USD nas próximas 48h";
   }
   Rotulo(PFX + "l7", x, y + 7 * L, noticia, clrSilver);

   int by = y + L * LINHAS + 4;
   bool pausado = pausaManual || pausaDiaAte > TimeCurrent() || pausaSemanaAte > TimeCurrent();
   Botao(PFX + "bPausa", x, by, 170, pausado ? "Retomar" : "Pausar entradas", pausado ? C'0,120,60' : C'150,110,0');
   int bx = x + (int)ObjectGetInteger(0, PFX + "bPausa", OBJPROP_XSIZE) + 8;
   Botao(PFX + "bZero",  bx, by, 170, "Stops no zero a zero", C'40,70,140');
   bx += (int)ObjectGetInteger(0, PFX + "bZero", OBJPROP_XSIZE) + 8;
   Botao(PFX + "bFecha", bx, by, 180, "Fechar todas", C'170,40,40');
   bx += (int)ObjectGetInteger(0, PFX + "bFecha", OBJPROP_XSIZE) + 8;
   int bh = (int)ObjectGetInteger(0, PFX + "bFecha", OBJPROP_YSIZE);
   painelLarg = MathMax(painelLarg, bx - InpPainelX);
   string fundo = PFX + "fundo";
   ObjectSetInteger(0, fundo, OBJPROP_XSIZE, painelLarg);
   ObjectSetInteger(0, fundo, OBJPROP_YSIZE, (by - InpPainelY) + bh + 8);
   ChartRedraw();
}

void OnTimer()
{
   if(InpPainel) AtualizarPainel();
}

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id != CHARTEVENT_OBJECT_CLICK || StringFind(sparam, PFX + "b") != 0) return;
   ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
   if(sparam == PFX + "bPausa")
   {
      if(pausaManual || pausaDiaAte > TimeCurrent() || pausaSemanaAte > TimeCurrent())
      {
         pausaManual = false; pausaDiaAte = 0; pausaSemanaAte = 0;
         Registrar("retomou", -1, 0, 0, "botão");
      }
      else
      {
         pausaManual = true;
         Registrar("pausou", -1, 0, 0, "botão: não abre novas entradas; as posições abertas seguem com stop e alvo");
      }
      GVSet("pausa", pausaManual ? 1 : 0);
      GVSet("pausaDiaAte", (double)pausaDiaAte);
      GVSet("pausaSemanaAte", (double)pausaSemanaAte);
   }
   else if(sparam == PFX + "bZero")
   {
      ulong tks[];
      int n = MinhasPosicoes(tks);
      for(int i = 0; i < n; i++)
      {
         if(!PositionSelectByTicket(tks[i])) continue;
         if(NoZeroSelecionada()) continue;
         int dir = DirSelecionada();
         double e = PositionGetDouble(POSITION_PRICE_OPEN);
         // só funciona se o preço já estiver além da entrada + folga
         MudarStop(tks[i], e + dir * InpFolgaPontos * _Point, "botão zero a zero");
      }
   }
   else if(sparam == PFX + "bFecha")
   {
      FecharTudo("botão Fechar todas");
   }
   AtualizarPainel();
}
//+------------------------------------------------------------------+
