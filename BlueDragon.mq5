//+------------------------------------------------------------------+
//| BlueDragon.mq5  (v0.13)                                          |
//| 0.13 = código da 0.10 (a melhor no seu Testador) + duas chaves  |
//| de teste DESLIGADAS: InpFiltroEMA e InpZeroCobreSwap. Com o     |
//| padrão, opera exatamente como a 0.10. Os recursos da 0.11/0.12  |
//| (alvo em US$, meta do dia, tempo do gráfico) ficaram de fora.   |
//| Robô próprio da Mesa para ouro (XAUUSD). O oposto do RedDragon:  |
//| segue a tendência, corta a perda cedo e deixa o ganho correr.    |
//|                                                                  |
//| REGRA                                                            |
//|  1. Sinal no tempo gráfico InpTempo (padrão H4), só com a vela   |
//|     fechada: fechou acima da máxima das InpCanal velas           |
//|     anteriores = compra; abaixo da mínima = venda.               |
//|  2. Entra na abertura da vela seguinte. Uma posição por vez.     |
//|  3. Stop = InpStopATR x ATR(14) do mesmo tempo gráfico, gravado  |
//|     na ordem. Alvo = InpAlvoRR x o stop (padrão 3 para 1).       |
//|  4. Zero a zero: quando uma vela fecha InpZeroAZeroR vezes o     |
//|     risco a favor, o stop vai para a entrada (+ folga de custo). |
//|  5. Opcional: depois do zero a zero, o stop acompanha o preço a  |
//|     InpTrailATR x ATR do fechamento (0 = desligado).             |
//|  6. Lote calculado para perder InpRiscoPct do saldo no stop.     |
//|                                                                  |
//| PESQUISA (tools/pesquisa_bluedragon.py; 720 combinações)         |
//|  Padrão (H4, canal 20, stop 2 ATR, alvo 3x, zero a zero em 1x),  |
//|  risco 1% por operação, custo US$0,17 a US$3.700:                |
//|   - ticks Dukascopy 2011-2018: 357 operações, +0,20R em média,   |
//|     +93% no total, queda máxima 13%, positivo em 7 de 8 anos.    |
//|     Com custo de US$0,45: +0,16R, +73%.                          |
//|   - 2026 (M5 do MT5): 49 operações, +0,22R, +11%, queda 4%.      |
//|  No H4, 195 de 218 combinações deram lucro nos três períodos.    |
//|  Pior sequência: 7 a 9 perdas seguidas. Acerto ~45-50%.          |
//|  Não testado em 2019-2025. Rode no Testador antes de usar.       |
//|  Testador do usuário (H4, 2017-2026, 1%): +51,5%, PF 1,16.       |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "0.13"
#property description "Blue Dragon: rompimento a favor da tendência com stop, alvo 3x e zero a zero."

#include <Trade\Trade.mqh>

input group "Sinal"
input ENUM_TIMEFRAMES InpTempo     = PERIOD_H4; // Tempo gráfico do sinal
input int    InpCanal             = 20;    // Velas do canal (máxima/mínima anteriores)
input int    InpATRPeriodo        = 14;    // Períodos do ATR
input bool   InpCompras           = true;  // Operar compras
input bool   InpVendas            = true;  // Operar vendas
input bool   InpFiltroEMA         = false; // TESTE: compra só acima da EMA e venda só abaixo (0.10 = não)
input int    InpEMAPeriodo        = 200;   // Períodos da EMA do filtro (mesmo tempo do sinal)

input group "Stop, alvo e risco"
input double InpRiscoPct          = 1.0;   // % do saldo perdido se o stop for atingido
input double InpStopATR           = 2.0;   // Stop = X vezes o ATR
input double InpAlvoRR            = 3.0;   // Alvo = X vezes o stop (0 = sem alvo)
input double InpZeroAZeroR        = 1.0;   // Leva o stop para a entrada quando andar X vezes o risco a favor (0 = desliga)
input int    InpFolgaPontos       = 30;    // Folga do zero a zero acima/abaixo da entrada, em pontos (cobre custo)
input bool   InpZeroCobreSwap     = false; // TESTE: zero a zero sobe a folga para cobrir o swap já pago (0.10 = não)
input double InpTrailATR          = 0.0;   // Depois do zero a zero, stop acompanha a X ATR do fechamento (0 = desliga)
input double InpLoteMaxOrdem      = 5.0;   // Lote máximo por ordem (trava)

input group "Travas (0 = desliga)"
input double InpPerdaDiariaPct    = 3.0;   // Perda do dia (% do saldo do início do dia) que fecha tudo e pausa até amanhã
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
#define VERSAO "0.13"

CTrade   trade;
int      hATR = INVALID_HANDLE;
int      hEMA = INVALID_HANDLE;
bool     pausaManual = false;
datetime pausaDiaAte = 0;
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
   string nome = "MesaTrading\\BlueDragon_" + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ".csv";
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
      InpHoraInicio < 0 || InpHoraFim > 24 || InpHoraInicio >= InpHoraFim)
   {
      Print("BlueDragon: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   hATR = iATR(_Symbol, InpTempo, InpATRPeriodo);
   if(hATR == INVALID_HANDLE)
   {
      Print("BlueDragon: não consegui criar o ATR.");
      return(INIT_FAILED);
   }
   if(InpFiltroEMA)
   {
      if(InpEMAPeriodo < 2) { Print("BlueDragon: período da EMA inválido."); return(INIT_PARAMETERS_INCORRECT); }
      hEMA = iMA(_Symbol, InpTempo, InpEMAPeriodo, 0, MODE_EMA, PRICE_CLOSE);
      if(hEMA == INVALID_HANDLE)
      {
         Print("BlueDragon: não consegui criar a EMA.");
         return(INIT_FAILED);
      }
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(20);
   pausaManual = GVGet("pausa", 0) > 0;
   pausaDiaAte = (datetime)(long)GVGet("pausaDiaAte", 0);
   ultimaVela  = iTime(_Symbol, InpTempo, 0);   // não entra no meio de uma vela já começada
   Registrar("inicio", -1, 0, 0, "versao " + VERSAO);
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

// Devolve o ticket da posição do robô (0 = nenhuma) e deixa ela selecionada
ulong MinhaPosicaoAberta()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && MinhaPosicao(tk)) return(tk);
   }
   return(0);
}

bool RecusaPorPreco(uint rc)
{
   return(rc == TRADE_RETCODE_REQUOTE || rc == TRADE_RETCODE_PRICE_CHANGED ||
          rc == TRADE_RETCODE_PRICE_OFF || rc == TRADE_RETCODE_TIMEOUT ||
          rc == TRADE_RETCODE_CONNECTION);
}

void FecharTudo(string motivo)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk)) continue;
      int lado = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 0 : 1;
      double vol = PositionGetDouble(POSITION_VOLUME);
      bool ok = false;
      for(int t = 0; t < InpTentativas && !ok; t++)
      {
         ok = trade.PositionClose(tk);
         if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
         if(!ok) Sleep(300);
      }
      if(ok) Registrar("fechou", lado, vol, trade.ResultPrice(), motivo);
      else   Registrar("falha_fechar", lado, vol, 0, motivo + ": " + trade.ResultRetcodeDescription());
   }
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
      Registrar("stop_adiado", dir == 1 ? 0 : 1, 0, novoSL, motivo + ": preço voltou para perto do novo stop");
      return(false);
   }
   if(!trade.PositionModify(tk, novoSL, tp))
   {
      Registrar("falha_stop", -1, 0, novoSL, trade.ResultRetcodeDescription());
      return(false);
   }
   int lado = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 0 : 1;
   Registrar("stop", lado, PositionGetDouble(POSITION_VOLUME), novoSL, motivo);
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

double LotePeloRisco(double distStop)
{
   double tickValor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0 || distStop <= 0) return(0.0);
   double risco = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoPct / 100.0;
   return(risco / (distStop * tickValor / tickTam));
}

// Máxima e mínima das InpCanal velas antes da última vela fechada
bool Canal(double &maxima, double &minima)
{
   double hi[], lo[];
   if(CopyHigh(_Symbol, InpTempo, 2, InpCanal, hi) != InpCanal) return(false);
   if(CopyLow(_Symbol, InpTempo, 2, InpCanal, lo) != InpCanal) return(false);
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
   if(CopyClose(_Symbol, InpTempo, 1, 1, c) != 1) return(0.0);
   return(c[0]);
}

datetime InicioDoDia(datetime t) { return(t - (t % 86400)); }

double ResultadoDia(double &saldoInicioDia)
{
   double fechado = 0.0;
   if(HistorySelect(InicioDoDia(TimeCurrent()), TimeCurrent() + 60))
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
   ulong tk = MinhaPosicaoAberta();
   if(tk > 0) flut = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   saldoInicioDia = AccountInfoDouble(ACCOUNT_BALANCE) - fechado;
   return(fechado + flut);
}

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

void TentarEntrar(int lado, double atr)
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
   double dist = InpStopATR * atr;
   double entrada = (lado == 0) ? ask : bid;
   double sl = (lado == 0) ? entrada - dist : entrada + dist;
   double tp = 0.0;
   if(InpAlvoRR > 0) tp = (lado == 0) ? entrada + InpAlvoRR * dist : entrada - InpAlvoRR * dist;

   double lote = AjustarLote(LotePeloRisco(dist));
   double maxV = MathMin(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), InpLoteMaxOrdem);
   if(lote > maxV) lote = AjustarLote(maxV);
   if(lote < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
   {
      Registrar("sem_lote", lado, LotePeloRisco(dist), 0, "saldo pequeno para o risco escolhido");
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
      GVSet("risco", dist);   // distância original do stop, usada no zero a zero
      Registrar("entrada", lado, lote, trade.ResultPrice(),
                StringFormat("stop %s alvo %s risco %.2f", DoubleToString(sl, _Digits), DoubleToString(tp, _Digits), dist));
   }
   else Registrar("recusada", lado, lote, 0, trade.ResultRetcodeDescription());
}

//+------------------------------------------------------------------+
//| Gestão da posição na virada da vela: zero a zero e stop móvel    |
//+------------------------------------------------------------------+
void GerirPosicao(ulong tk, double atr)
{
   if(!PositionSelectByTicket(tk)) return;
   int    dir   = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   double e     = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl    = PositionGetDouble(POSITION_SL);
   double risco = GVGet("risco", 0.0);
   if(risco <= 0 && sl > 0) risco = MathAbs(e - sl);
   if(risco <= 0) return;
   double c = FechamentoAnterior();
   if(c <= 0) return;

   double folga = InpFolgaPontos * _Point;
   if(InpZeroCobreSwap)
   {
      // soma à folga o swap já pago, convertido em preço
      double swap = PositionGetDouble(POSITION_SWAP);
      double vol  = PositionGetDouble(POSITION_VOLUME);
      double tv   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
      double ts   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
      if(swap < 0 && vol > 0 && tv > 0 && ts > 0) folga += -swap / (vol * tv / ts);
   }
   bool noZero = (sl > 0) && ((dir == 1 && sl >= e) || (dir == -1 && sl <= e));

   if(InpZeroAZeroR > 0 && !noZero && (c - e) * dir >= InpZeroAZeroR * risco)
   {
      if(MudarStop(tk, e + dir * folga, "zero a zero")) noZero = true;
   }
   if(InpTrailATR > 0 && noZero && atr > 0)
   {
      double novo = c - dir * InpTrailATR * atr;
      if(PositionSelectByTicket(tk)) sl = PositionGetDouble(POSITION_SL);
      if((dir == 1 && novo > sl + _Point) || (dir == -1 && novo < sl - _Point))
         MudarStop(tk, novo, "stop móvel");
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
      if(saldoIni > 0 && res <= -saldoIni * InpPerdaDiariaPct / 100.0)
      {
         FecharTudo("perda diária");
         pausaDiaAte = InicioDoDia(TimeCurrent()) + 86400;
         GVSet("pausaDiaAte", (double)pausaDiaAte);
      }
   }

   // Sexta-feira (opcional)
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta && MinhaPosicaoAberta() > 0)
      FecharTudo("fechamento de sexta");

   // Tudo o mais só na virada da vela do sinal
   datetime vela = iTime(_Symbol, InpTempo, 0);
   if(vela == 0 || vela == ultimaVela) { if(InpPainel) AtualizarPainel(); return; }
   ultimaVela = vela;

   double atr = Buffer(hATR, 1);
   ulong tk = MinhaPosicaoAberta();
   if(tk > 0)
   {
      GerirPosicao(tk, atr);
   }
   else if(MotivoPausa() == "" && atr > 0)
   {
      double maxima, minima;
      double c = FechamentoAnterior();
      if(c > 0 && Canal(maxima, minima))
      {
         double ema = InpFiltroEMA ? Buffer(hEMA, 1) : 0.0;
         if(c > maxima && (!InpFiltroEMA || (ema > 0 && c > ema)))      TentarEntrar(0, atr);
         else if(c < minima && (!InpFiltroEMA || (ema > 0 && c < ema))) TentarEntrar(1, atr);
      }
   }
   if(InpPainel) AtualizarPainel();
}

// Registra saídas feitas pelo servidor (alvo, stop, stop-out)
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;
   long motivo = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   if(motivo != DEAL_REASON_TP && motivo != DEAL_REASON_SL && motivo != DEAL_REASON_SO) return;
   int lado = (HistoryDealGetInteger(trans.deal, DEAL_TYPE) == DEAL_TYPE_SELL) ? 0 : 1;
   string txt = (motivo == DEAL_REASON_TP) ? "alvo" : (motivo == DEAL_REASON_SL ? "stop" : "STOP-OUT da corretora");
   Registrar("fechou", lado, HistoryDealGetDouble(trans.deal, DEAL_VOLUME), HistoryDealGetDouble(trans.deal, DEAL_PRICE),
             txt + "; resultado " + DoubleToString(HistoryDealGetDouble(trans.deal, DEAL_PROFIT), 2));
}

//+------------------------------------------------------------------+
//| Painel e botões                                                  |
//+------------------------------------------------------------------+
#define LINHAS 6
#define LARGURA 470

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
   ObjectSetInteger(0, nome, OBJPROP_XSIZE, w);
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
   string s = EnumToString(InpTempo);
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
   string motivo = MotivoPausa();
   Rotulo(PFX + "l0", x, y, "BlueDragon " + VERSAO + "  |  " + NomeTempo() + " canal " + (string)InpCanal +
          "  |  " + (motivo == "" ? "OPERANDO" : "PAUSADO (" + motivo + ")"), motivo == "" ? clrDeepSkyBlue : clrOrange);

   string pos = "Posição: nenhuma";
   ulong tk = MinhaPosicaoAberta();
   if(tk > 0)
   {
      int    dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      double e   = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl  = PositionGetDouble(POSITION_SL);
      double tp  = PositionGetDouble(POSITION_TP);
      double r   = GVGet("risco", MathAbs(e - sl));
      double atual = (dir == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double emR = (r > 0) ? (atual - e) * dir / r : 0.0;
      bool noZero = (sl > 0) && ((dir == 1 && sl >= e) || (dir == -1 && sl <= e));
      pos = StringFormat("%s %.2f lote  entrada %s  stop %s  alvo %s  agora %+.2fR%s",
                         dir == 1 ? "COMPRA" : "VENDA", PositionGetDouble(POSITION_VOLUME),
                         DoubleToString(e, _Digits), DoubleToString(sl, _Digits), DoubleToString(tp, _Digits),
                         emR, noZero ? "  (no zero)" : "");
   }
   Rotulo(PFX + "l1", x, y + 16, pos, clrWhite);

   double maxima, minima;
   string canal = "Canal: carregando";
   if(Canal(maxima, minima))
      canal = "Compra se fechar acima de " + DoubleToString(maxima, _Digits) +
              "  |  Venda se fechar abaixo de " + DoubleToString(minima, _Digits);
   Rotulo(PFX + "l2", x, y + 32, canal, clrSilver);

   double saldoIni;
   double resDia = ResultadoDia(saldoIni);
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double margem = AccountInfoDouble(ACCOUNT_MARGIN);
   Rotulo(PFX + "l3", x, y + 48, StringFormat("Hoje: %+.2f %s  |  Risco por operação: %.1f%%  |  Nível de margem: %s",
                                              resDia, AccountInfoString(ACCOUNT_CURRENCY), InpRiscoPct,
                                              margem > 0 ? DoubleToString(eq / margem * 100.0, 0) + "%" : "-"),
          resDia >= 0 ? clrWhite : clrTomato);
   Rotulo(PFX + "l4", x, y + 64, StringFormat("Saldo %.2f  Patrimônio %.2f  Spread %d pts  ATR %s",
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
   Rotulo(PFX + "l5", x, y + 80, noticia, clrSilver);

   int by = y + 16 * LINHAS + 4;
   bool pausado = pausaManual || pausaDiaAte > TimeCurrent();
   Botao(PFX + "bPausa", x,       by, 140, pausado ? "Retomar" : "Pausar entradas", pausado ? C'0,120,60' : C'150,110,0');
   Botao(PFX + "bZero",  x + 148, by, 140, "Stop no zero a zero", C'40,70,140');
   Botao(PFX + "bFecha", x + 296, by, 158, "Fechar posição", C'170,40,40');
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
      if(pausaManual || pausaDiaAte > TimeCurrent())
      {
         pausaManual = false; pausaDiaAte = 0;
         Registrar("retomou", -1, 0, 0, "botão");
      }
      else
      {
         pausaManual = true;
         Registrar("pausou", -1, 0, 0, "botão: não abre novas entradas; a posição aberta segue com stop e alvo");
      }
      GVSet("pausa", pausaManual ? 1 : 0);
      GVSet("pausaDiaAte", (double)pausaDiaAte);
   }
   else if(sparam == PFX + "bZero")
   {
      ulong tk = MinhaPosicaoAberta();
      if(tk > 0)
      {
         int dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
         double e = PositionGetDouble(POSITION_PRICE_OPEN);
         // só funciona se o preço já estiver além da entrada + folga
         MudarStop(tk, e + dir * InpFolgaPontos * _Point, "botão zero a zero");
      }
   }
   else if(sparam == PFX + "bFecha")
   {
      FecharTudo("botão Fechar posição");
   }
   AtualizarPainel();
}
//+------------------------------------------------------------------+
