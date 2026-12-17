//+------------------------------------------------------------------+
//| BlueEagle.mq5  (v0.10)                                           |
//| Robô 2 da Mesa: as regras do Blue Dragon 1.0 em vários pares de  |
//| forex ao mesmo tempo, num único gráfico.                         |
//|                                                                  |
//| REGRA (igual ao Blue Dragon 1.0 = 0.10, sem nada otimizado)      |
//|  1. Para cada par da lista, sinal na vela H4 fechada: fechou     |
//|     acima da máxima das 20 velas anteriores = compra; abaixo da  |
//|     mínima = venda.                                              |
//|  2. Entra na abertura da vela seguinte. Uma posição por par.     |
//|  3. Stop = 2 x ATR(14) H4 e alvo = 3 x o stop, gravados na ordem.|
//|  4. Zero a zero: quando uma vela H4 fecha 1 x o risco a favor, o |
//|     stop vai para a entrada + 30 pontos.                         |
//|  5. Lote calculado para perder InpRiscoPct do saldo no stop.     |
//|  Travas da carteira: máximo de posições abertas ao mesmo tempo,  |
//|  máximo no mesmo sentido por moeda e perda do dia (todos os      |
//|  pares juntos).                                                  |
//|                                                                  |
//| PESQUISA: tools/pesquisa_robo2.py (ticks Dukascopy 2011-2018,    |
//| spread real, comissão US$7/lote, swap estimado). Resultados em   |
//| presets/VERSOES_BlueEagle.md. Ainda não compilado num MT5 real.  |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "0.10"
#property description "Blue Eagle 0.10: regras do Blue Dragon 1.0 (rompimento H4, stop 2 ATR, alvo 3x, zero a zero) em vários pares de forex."

#include <Trade\Trade.mqh>

input group "Pares"
input string InpSimbolos  = "EURUSD,USDJPY,GBPUSD,AUDUSD,USDCAD,USDCHF,NZDUSD,EURGBP,EURJPY,EURAUD,EURCAD,EURCHF,EURNZD,GBPJPY,GBPAUD,GBPCAD,GBPCHF,GBPNZD,AUDJPY,AUDCAD,AUDCHF,AUDNZD,NZDJPY,NZDCAD,NZDCHF,CADJPY,CADCHF,CHFJPY,USDSEK,USDNOK"; // Pares separados por vírgula
input string InpSufixo    = "";    // Sufixo dos símbolos na corretora (ex.: ".a"); vazio = nenhum

input group "Sinal (padrão = Blue Dragon 1.0)"
input ENUM_TIMEFRAMES InpTempo = PERIOD_H4; // Tempo gráfico do sinal
input int    InpCanal          = 20;    // Velas do canal
input int    InpATRPeriodo     = 14;    // Períodos do ATR
input bool   InpCompras        = true;  // Operar compras
input bool   InpVendas         = true;  // Operar vendas

input group "Stop, alvo e risco"
input double InpRiscoPct       = 0.5;   // % do saldo perdido se o stop de UMA operação for atingido
input double InpStopATR        = 2.0;   // Stop = X vezes o ATR
input double InpAlvoRR         = 3.0;   // Alvo = X vezes o stop (0 = sem alvo)
input double InpZeroAZeroR     = 1.0;   // Stop vai para a entrada quando a vela fecha X vezes o risco a favor (0 = desliga)
input int    InpFolgaPontos    = 30;    // Folga do zero a zero, em pontos do par
input double InpLoteMaxOrdem   = 5.0;   // Lote máximo por ordem (trava)

input group "Travas da carteira (0 = desliga)"
input int    InpMaxPosicoes    = 5;     // Máximo de posições abertas ao mesmo tempo (todos os pares)
input int    InpMaxPorMoeda    = 2;     // Máximo de posições que apostam na mesma moeda no mesmo sentido
input double InpPerdaDiariaPct = 3.0;   // Perda do dia (% do saldo do início do dia, todos os pares) que fecha tudo e pausa até amanhã
input double InpNivelMargemMin = 300;   // Não abre se o nível de margem ficar abaixo disto (%)
input double InpSpreadMaxStop  = 10.0;  // Não abre se o spread passar de X% da distância do stop
input int    InpTentativas     = 3;     // Tentativas quando a corretora recusa por preço
input ulong  InpMagic          = 20261220; // Número mágico

input group "Painel e registro"
input bool   InpPainel         = true;  // Mostrar painel e botões
input int    InpPainelX        = 10;    // Distância da esquerda (pixels)
input int    InpPainelY        = 25;    // Distância do topo (pixels)
input bool   InpRegistroCSV    = true;  // Gravar cada ação em CSV

#define PFX    "BEAGLE_"
#define NOME   "BlueEagle"
#define VERSAO "0.10"
#define MAXSIM 40

CTrade   trade;
string   Sim[];          // símbolos com sufixo
int      hATR[];
datetime UltVela[];
int      NSim = 0;
bool     pausaManual = false;
datetime pausaDiaAte = 0;

//+------------------------------------------------------------------+
//| Variáveis globais do terminal                                    |
//+------------------------------------------------------------------+
string NomeGV(string campo) { return(PFX + (string)InpMagic + "_" + campo); }
void   GVSet(string campo, double v) { GlobalVariableSet(NomeGV(campo), v); }
double GVGet(string campo, double padrao)
{
   if(!GlobalVariableCheck(NomeGV(campo))) return(padrao);
   return(GlobalVariableGet(NomeGV(campo)));
}

//+------------------------------------------------------------------+
//| Registro em CSV (padrão da Mesa; o detalhe leva "ativo <par>")   |
//+------------------------------------------------------------------+
void Registrar(string sim, string evento, int lado, double lote, double preco, string detalhe)
{
   string ladoTxt = (lado == 0) ? "compra" : (lado == 1 ? "venda" : "-");
   int dig = (sim == "") ? 5 : (int)SymbolInfoInteger(sim, SYMBOL_DIGITS);
   if(sim != "") detalhe = detalhe + (detalhe == "" ? "" : " ") + "ativo " + sim;
   PrintFormat("%s: %s %s %.2f @ %s %s", NOME, evento, ladoTxt, lote, DoubleToString(preco, dig), detalhe);
   if(!InpRegistroCSV) return;
   string nome = "MesaTrading\\" + NOME + "_" + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ".csv";
   int h = FileOpen(nome, FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, ';');
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0)
      FileWrite(h, "horario_servidor", "evento", "lado", "lote", "preco", "saldo", "patrimonio", "detalhe");
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), evento, ladoTxt,
             DoubleToString(lote, 2), DoubleToString(preco, dig),
             DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2),
             DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2), detalhe);
   FileClose(h);
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpCanal < 2 || InpATRPeriodo < 2 || InpRiscoPct <= 0 || InpRiscoPct > 2 || InpStopATR <= 0 ||
      InpAlvoRR < 0 || InpZeroAZeroR < 0 || InpTentativas < 1 || InpTentativas > 10 || InpMaxPosicoes < 0 || InpMaxPorMoeda < 0)
   {
      Print(NOME, ": parâmetros inválidos (risco por operação entre 0 e 2%).");
      return(INIT_PARAMETERS_INCORRECT);
   }
   string partes[];
   int n = StringSplit(InpSimbolos, ',', partes);
   ArrayResize(Sim, 0); ArrayResize(hATR, 0); ArrayResize(UltVela, 0); NSim = 0;
   for(int i = 0; i < n && NSim < MAXSIM; i++)
   {
      string s = partes[i];
      StringTrimLeft(s); StringTrimRight(s);
      if(s == "") continue;
      s = s + InpSufixo;
      if(!SymbolSelect(s, true))
      {
         Registrar("", "sem_simbolo", -1, 0, 0, "par " + s + " não existe nesta corretora");
         continue;
      }
      int h = iATR(s, InpTempo, InpATRPeriodo);
      if(h == INVALID_HANDLE)
      {
         Registrar("", "sem_simbolo", -1, 0, 0, "não consegui criar o ATR de " + s);
         continue;
      }
      ArrayResize(Sim, NSim + 1); ArrayResize(hATR, NSim + 1); ArrayResize(UltVela, NSim + 1);
      Sim[NSim] = s; hATR[NSim] = h;
      UltVela[NSim] = iTime(s, InpTempo, 0);   // não entra no meio de uma vela já começada
      NSim++;
   }
   if(NSim == 0)
   {
      Print(NOME, ": nenhum par válido na lista.");
      return(INIT_FAILED);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(20);
   pausaManual = GVGet("pausa", 0) > 0;
   pausaDiaAte = (datetime)(long)GVGet("pausaDiaAte", 0);
   Registrar("", "inicio", -1, 0, 0, "versao " + VERSAO + " pares " + (string)NSim);
   if(InpPainel) CriarPainel();
   EventSetTimer(1);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   for(int i = 0; i < NSim; i++) if(hATR[i] != INVALID_HANDLE) IndicatorRelease(hATR[i]);
   ObjectsDeleteAll(0, PFX);
   ChartRedraw();
}

//+------------------------------------------------------------------+
//| Posições do robô                                                 |
//+------------------------------------------------------------------+
bool DoRobo(ulong tk)
{
   if(!PositionSelectByTicket(tk)) return(false);
   return(PositionGetInteger(POSITION_MAGIC) == (long)InpMagic);
}

// Ticket da posição do robô no par (0 = nenhuma), deixando-a selecionada
ulong PosicaoDoPar(string s)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && DoRobo(tk) && PositionGetString(POSITION_SYMBOL) == s) return(tk);
   }
   return(0);
}

int PosicoesAbertas()
{
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && DoRobo(tk)) n++;
   }
   return(n);
}

// Moedas base e cotada do par (as 3 primeiras e as 3 seguintes letras do nome)
string Base(string s)   { return(StringSubstr(s, 0, 3)); }
string Cotada(string s) { return(StringSubstr(s, 3, 3)); }

// Quantas posições abertas apostam na moeda 'm' no sentido 'sinal' (+1 = alta da moeda, -1 = queda)
int ApostasNaMoeda(string m, int sinal)
{
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !DoRobo(tk)) continue;
      string s = PositionGetString(POSITION_SYMBOL);
      int dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      if(Base(s) == m && dir == sinal) n++;
      if(Cotada(s) == m && -dir == sinal) n++;
   }
   return(n);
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
      if(tk == 0 || !DoRobo(tk)) continue;
      string s = PositionGetString(POSITION_SYMBOL);
      int lado = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 0 : 1;
      double vol = PositionGetDouble(POSITION_VOLUME);
      long pid = PositionGetInteger(POSITION_IDENTIFIER);
      bool ok = false;
      for(int t = 0; t < InpTentativas && !ok; t++)
      {
         ok = trade.PositionClose(tk);
         if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
         if(!ok) Sleep(300);
      }
      if(ok) Registrar(s, "fechou", lado, vol, trade.ResultPrice(), motivo + " pos " + (string)pid);
      else   Registrar(s, "falha_fechar", lado, vol, 0, motivo + ": " + trade.ResultRetcodeDescription());
   }
}

bool MudarStop(ulong tk, double novoSL, string motivo)
{
   if(!PositionSelectByTicket(tk)) return(false);
   string s = PositionGetString(POSITION_SYMBOL);
   int dig = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
   double pt = SymbolInfoDouble(s, SYMBOL_POINT);
   double tp = PositionGetDouble(POSITION_TP);
   int    dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   long   pid = PositionGetInteger(POSITION_IDENTIFIER);
   double atual = (dir == 1) ? SymbolInfoDouble(s, SYMBOL_BID) : SymbolInfoDouble(s, SYMBOL_ASK);
   double minimo = (double)SymbolInfoInteger(s, SYMBOL_TRADE_STOPS_LEVEL) * pt;
   novoSL = NormalizeDouble(novoSL, dig);
   if((atual - novoSL) * dir <= minimo)
   {
      Registrar(s, "stop_adiado", dir == 1 ? 0 : 1, 0, novoSL, motivo + ": preço perto do novo stop pos " + (string)pid);
      return(false);
   }
   if(!trade.PositionModify(tk, novoSL, tp))
   {
      Registrar(s, "falha_stop", -1, 0, novoSL, trade.ResultRetcodeDescription() + " pos " + (string)pid);
      return(false);
   }
   Registrar(s, "stop", dir == 1 ? 0 : 1, PositionGetDouble(POSITION_VOLUME), novoSL, motivo + " pos " + (string)pid);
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

double AjustarLote(string s, double lote)
{
   double passo = SymbolInfoDouble(s, SYMBOL_VOLUME_STEP);
   if(passo <= 0) passo = 0.01;
   return(MathFloor(lote / passo + 1e-9) * passo);
}

double LotePeloRisco(string s, double distStop)
{
   double tickValor = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0 || distStop <= 0) return(0.0);
   return(AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoPct / 100.0 / (distStop * tickValor / tickTam));
}

bool Canal(string s, double &maxima, double &minima)
{
   double hi[], lo[];
   if(CopyHigh(s, InpTempo, 2, InpCanal, hi) != InpCanal) return(false);
   if(CopyLow(s, InpTempo, 2, InpCanal, lo) != InpCanal) return(false);
   maxima = hi[0]; minima = lo[0];
   for(int i = 1; i < InpCanal; i++)
   {
      if(hi[i] > maxima) maxima = hi[i];
      if(lo[i] < minima) minima = lo[i];
   }
   return(true);
}

double FechamentoAnterior(string s)
{
   double c[];
   if(CopyClose(s, InpTempo, 1, 1, c) != 1) return(0.0);
   return(c[0]);
}

datetime InicioDoDia(datetime t) { return(t - (t % 86400)); }

// Resultado do dia de todos os pares do robô (fechado + aberto)
double ResultadoDia(double &saldoInicioDia)
{
   double fechado = 0.0;
   if(HistorySelect(InicioDoDia(TimeCurrent()), TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0 || HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
         fechado += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) +
                    HistoryDealGetDouble(d, DEAL_COMMISSION);
      }
   }
   double flut = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && DoRobo(tk)) flut += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   saldoInicioDia = AccountInfoDouble(ACCOUNT_BALANCE) - fechado;
   return(fechado + flut);
}

string MotivoPausa()
{
   if(pausaManual) return("pausado no botão");
   if(pausaDiaAte > TimeCurrent()) return("perda diária atingida");
   return("");
}

//+------------------------------------------------------------------+
//| Entrada                                                          |
//+------------------------------------------------------------------+
bool MargemOk(string s, int lado, double lote, string &motivo)
{
   double preco = (lado == 0) ? SymbolInfoDouble(s, SYMBOL_ASK) : SymbolInfoDouble(s, SYMBOL_BID);
   double margem = 0.0;
   if(!OrderCalcMargin(lado == 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, s, lote, preco, margem))
   {
      motivo = "não consegui calcular a margem";
      return(false);
   }
   if(margem > AccountInfoDouble(ACCOUNT_MARGIN_FREE)) { motivo = "margem livre insuficiente"; return(false); }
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

void TentarEntrar(string s, int lado, double atr)
{
   if(lado == 0 && !InpCompras) return;
   if(lado == 1 && !InpVendas)  return;
   int dir = (lado == 0) ? 1 : -1;
   if(InpMaxPosicoes > 0 && PosicoesAbertas() >= InpMaxPosicoes)
   {
      Registrar(s, "bloqueada", lado, 0, 0, "máximo de posições abertas");
      return;
   }
   if(InpMaxPorMoeda > 0 && (ApostasNaMoeda(Base(s), dir) >= InpMaxPorMoeda || ApostasNaMoeda(Cotada(s), -dir) >= InpMaxPorMoeda))
   {
      Registrar(s, "bloqueada", lado, 0, 0, "máximo de posições na mesma moeda");
      return;
   }
   int dig = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
   double ask = SymbolInfoDouble(s, SYMBOL_ASK);
   double bid = SymbolInfoDouble(s, SYMBOL_BID);
   double dist = InpStopATR * atr;
   if(InpSpreadMaxStop > 0 && ask - bid > dist * InpSpreadMaxStop / 100.0)
   {
      Registrar(s, "sem_entrada", lado, 0, 0, "spread alto");
      return;
   }
   double entrada = (lado == 0) ? ask : bid;
   double sl = entrada - dir * dist;
   double tp = (InpAlvoRR > 0) ? entrada + dir * InpAlvoRR * dist : 0.0;
   double lote = AjustarLote(s, LotePeloRisco(s, dist));
   double maxV = MathMin(SymbolInfoDouble(s, SYMBOL_VOLUME_MAX), InpLoteMaxOrdem);
   if(lote > maxV) lote = AjustarLote(s, maxV);
   if(lote < SymbolInfoDouble(s, SYMBOL_VOLUME_MIN))
   {
      Registrar(s, "sem_lote", lado, 0, 0, "lote calculado " + DoubleToString(LotePeloRisco(s, dist), 4) + " abaixo do mínimo");
      return;
   }
   string motivo = "";
   if(!MargemOk(s, lado, lote, motivo)) { Registrar(s, "bloqueada", lado, lote, 0, motivo); return; }
   bool ok = false;
   for(int k = 0; k < InpTentativas && !ok; k++)
   {
      ok = (lado == 0) ? trade.Buy(lote, s, 0.0, NormalizeDouble(sl, dig), NormalizeDouble(tp, dig), NOME)
                       : trade.Sell(lote, s, 0.0, NormalizeDouble(sl, dig), NormalizeDouble(tp, dig), NOME);
      if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
      if(!ok) Sleep(300);
   }
   if(ok)
   {
      long pid = 0;
      ulong tk = PosicaoDoPar(s);
      if(tk > 0) pid = PositionGetInteger(POSITION_IDENTIFIER);
      GVSet("r" + (string)pid, dist);   // distância original do stop, usada no zero a zero
      Registrar(s, "entrada", lado, lote, trade.ResultPrice(),
                StringFormat("stop %s alvo %s risco %s pos %I64d", DoubleToString(sl, dig), DoubleToString(tp, dig),
                             DoubleToString(dist, dig), pid));
   }
   else Registrar(s, "recusada", lado, lote, 0, trade.ResultRetcodeDescription());
}

//+------------------------------------------------------------------+
//| Zero a zero na virada da vela                                    |
//+------------------------------------------------------------------+
void GerirPosicao(ulong tk)
{
   if(!PositionSelectByTicket(tk)) return;
   string s   = PositionGetString(POSITION_SYMBOL);
   int    dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   double e   = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl  = PositionGetDouble(POSITION_SL);
   long   pid = PositionGetInteger(POSITION_IDENTIFIER);
   double risco = GVGet("r" + (string)pid, 0.0);
   if(risco <= 0 && sl > 0) risco = MathAbs(e - sl);
   if(risco <= 0 || InpZeroAZeroR <= 0) return;
   bool noZero = (sl > 0) && ((dir == 1 && sl >= e) || (dir == -1 && sl <= e));
   if(noZero) return;
   double c = FechamentoAnterior(s);
   if(c > 0 && (c - e) * dir >= InpZeroAZeroR * risco)
      MudarStop(tk, e + dir * InpFolgaPontos * SymbolInfoDouble(s, SYMBOL_POINT), "zero a zero");
}

//+------------------------------------------------------------------+
//| Cada par na virada da sua vela H4                                |
//+------------------------------------------------------------------+
void ProcessarPar(int i)
{
   string s = Sim[i];
   datetime vela = iTime(s, InpTempo, 0);
   if(vela == 0 || vela == UltVela[i]) return;
   // espera o primeiro preço da vela nova antes de decidir
   MqlTick tk;
   if(!SymbolInfoTick(s, tk) || tk.time < vela) return;
   UltVela[i] = vela;

   ulong pos = PosicaoDoPar(s);
   if(pos > 0) { GerirPosicao(pos); return; }
   if(MotivoPausa() != "") return;
   double atr = Buffer(hATR[i], 1);
   if(atr <= 0) return;
   double maxima, minima;
   double c = FechamentoAnterior(s);
   if(c <= 0 || !Canal(s, maxima, minima)) return;
   if(c > maxima)      TentarEntrar(s, 0, atr);
   else if(c < minima) TentarEntrar(s, 1, atr);
}

void Ciclo()
{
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
   for(int i = 0; i < NSim; i++) ProcessarPar(i);
   if(InpPainel) AtualizarPainel();
}

void OnTick()  { Ciclo(); }
void OnTimer() { Ciclo(); }

// Registra saídas feitas pelo servidor (alvo, stop, stop-out)
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;
   long motivo = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   if(motivo != DEAL_REASON_TP && motivo != DEAL_REASON_SL && motivo != DEAL_REASON_SO) return;
   string s = HistoryDealGetString(trans.deal, DEAL_SYMBOL);
   long pid = HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID);
   int lado = (HistoryDealGetInteger(trans.deal, DEAL_TYPE) == DEAL_TYPE_SELL) ? 0 : 1;
   string txt = (motivo == DEAL_REASON_TP) ? "alvo" : (motivo == DEAL_REASON_SL ? "stop" : "STOP-OUT da corretora");
   Registrar(s, "fechou", lado, HistoryDealGetDouble(trans.deal, DEAL_VOLUME), HistoryDealGetDouble(trans.deal, DEAL_PRICE),
             txt + "; resultado " + DoubleToString(HistoryDealGetDouble(trans.deal, DEAL_PROFIT), 2) +
             " swap " + DoubleToString(HistoryDealGetDouble(trans.deal, DEAL_SWAP), 2) +
             " comissao " + DoubleToString(HistoryDealGetDouble(trans.deal, DEAL_COMMISSION), 2) + " pos " + (string)pid);
   GlobalVariableDel(NomeGV("r" + (string)pid));
}

//+------------------------------------------------------------------+
//| Painel e botões                                                  |
//+------------------------------------------------------------------+
#define LINHAS_POS 10
#define LARGURA 520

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
      ObjectSetInteger(0, fundo, OBJPROP_YSIZE, 16 * (LINHAS_POS + 3) + 40);
      ObjectSetInteger(0, fundo, OBJPROP_BGCOLOR, C'16,40,48');
      ObjectSetInteger(0, fundo, OBJPROP_BORDER_TYPE, BORDER_FLAT);
      ObjectSetInteger(0, fundo, OBJPROP_COLOR, C'60,120,140');
      ObjectSetInteger(0, fundo, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, fundo, OBJPROP_HIDDEN, true);
   }
   AtualizarPainel();
}

void AtualizarPainel()
{
   if(!InpPainel) return;
   if(MQLInfoInteger(MQL_TESTER) && !MQLInfoInteger(MQL_VISUAL_MODE)) return;
   static uint ultimo = 0;
   if(GetTickCount() - ultimo < 1000) return;
   ultimo = GetTickCount();

   int x = InpPainelX + 8, y = InpPainelY + 6;
   string motivo = MotivoPausa();
   int abertas = PosicoesAbertas();
   Rotulo(PFX + "l0", x, y, StringFormat("%s %s  |  %d pares H4  |  %s", NOME, VERSAO, NSim,
          motivo == "" ? "OPERANDO" : "PAUSADO (" + motivo + ")"), motivo == "" ? clrAquamarine : clrOrange);
   double saldoIni;
   double resDia = ResultadoDia(saldoIni);
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   Rotulo(PFX + "l1", x, y + 16, StringFormat("Posições %d/%d  |  Risco %.2f%% por operação  |  Hoje %+.2f  |  Patrimônio %.2f",
          abertas, InpMaxPosicoes, InpRiscoPct, resDia, eq), resDia >= 0 ? clrWhite : clrTomato);
   int linha = 0;
   for(int i = PositionsTotal() - 1; i >= 0 && linha < LINHAS_POS; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !DoRobo(tk)) continue;
      string s = PositionGetString(POSITION_SYMBOL);
      int dig = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
      int dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      double e = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      double r = GVGet("r" + (string)PositionGetInteger(POSITION_IDENTIFIER), MathAbs(e - sl));
      double atual = (dir == 1) ? SymbolInfoDouble(s, SYMBOL_BID) : SymbolInfoDouble(s, SYMBOL_ASK);
      double emR = (r > 0) ? (atual - e) * dir / r : 0.0;
      bool noZero = (sl > 0) && ((dir == 1 && sl >= e) || (dir == -1 && sl <= e));
      Rotulo(PFX + "p" + (string)linha, x, y + 32 + 16 * linha,
             StringFormat("%-8s %-6s %.2f  entrada %s  agora %+.2fR%s", s, dir == 1 ? "COMPRA" : "VENDA",
                          PositionGetDouble(POSITION_VOLUME), DoubleToString(e, dig), emR, noZero ? "  (no zero)" : ""), clrWhite);
      linha++;
   }
   for(int k = linha; k < LINHAS_POS; k++) Rotulo(PFX + "p" + (string)k, x, y + 32 + 16 * k, k == 0 && linha == 0 ? "Nenhuma posição aberta" : "", clrSilver);
   Rotulo(PFX + "l2", x, y + 32 + 16 * LINHAS_POS, StringFormat("Saldo %.2f  |  Limite: %d por moeda no mesmo sentido  |  Perda do dia %.1f%%",
          saldo, InpMaxPorMoeda, InpPerdaDiariaPct), clrSilver);
   int by = y + 32 + 16 * (LINHAS_POS + 1) + 4;
   bool pausado = pausaManual || pausaDiaAte > TimeCurrent();
   Botao(PFX + "bPausa", x,       by, 160, pausado ? "Retomar" : "Pausar entradas", pausado ? C'0,120,60' : C'150,110,0');
   Botao(PFX + "bZero",  x + 168, by, 160, "Zero a zero em todas", C'40,70,140');
   Botao(PFX + "bFecha", x + 336, by, 160, "Fechar todas", C'170,40,40');
   ChartRedraw();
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
         Registrar("", "retomou", -1, 0, 0, "botão");
      }
      else
      {
         pausaManual = true;
         Registrar("", "pausou", -1, 0, 0, "botão: não abre novas entradas; as posições abertas seguem com stop e alvo");
      }
      GVSet("pausa", pausaManual ? 1 : 0);
      GVSet("pausaDiaAte", (double)pausaDiaAte);
   }
   else if(sparam == PFX + "bZero")
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong tk = PositionGetTicket(i);
         if(tk == 0 || !DoRobo(tk)) continue;
         string s = PositionGetString(POSITION_SYMBOL);
         int dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
         double e = PositionGetDouble(POSITION_PRICE_OPEN);
         MudarStop(tk, e + dir * InpFolgaPontos * SymbolInfoDouble(s, SYMBOL_POINT), "botão zero a zero");
      }
   }
   else if(sparam == PFX + "bFecha")
   {
      FecharTudo("botão Fechar todas");
   }
   AtualizarPainel();
}
//+------------------------------------------------------------------+
