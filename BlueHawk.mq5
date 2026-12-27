//+------------------------------------------------------------------+
//| BlueHawk.mq5  (v0.10, 27/12/2026)  nome provisório               |
//| Robô próprio da Mesa para ouro (XAUUSD): rompimento de topo e    |
//| fundo de swing do H1 com ordens stop. SÓ PARA TESTE.             |
//|                                                                  |
//| REGRA                                                            |
//|  1. A cada vela H1 fechada, acha o topo de swing mais próximo    |
//|     acima do preço e o fundo mais próximo abaixo, nas últimas    |
//|     InpOlhar velas, ainda não rompidos. Topo de swing = máxima   |
//|     maior que as InpPivo velas de cada lado.                     |
//|  2. Deixa uma ordem de compra stop no topo (+ spread) e uma de   |
//|     venda stop no fundo. Cada nível só é operado uma vez.        |
//|  3. Stop e alvo já vão na ordem, em ATR(14) do H1: acompanham a  |
//|     volatilidade em vez de serem fixos em dólares.               |
//|  4. Uma posição por vez: ao entrar, cancela a ordem do outro     |
//|     lado.                                                        |
//|  5. Stop móvel: depois de andar InpTrailInicioATR a favor, o     |
//|     stop segue o melhor preço a InpTrailDistATR. Só anda a favor.|
//|  6. Lote para perder InpRiscoPct do saldo no stop.               |
//|  7. Na sexta, cancela as ordens e fecha tudo às InpHoraSexta.    |
//|                                                                  |
//| ORIGEM: ideia geral (rompimento de swing) de descrição pública   |
//| de robôs do mercado. Regras, valores e código são da Mesa.       |
//| PESQUISA: tools/pesquisa_swing.py (velas M5, 2011-2026): existe  |
//| vantagem pequena nos primeiros minutos; se sobra lucro depois    |
//| dos custos só o Testador com ticks reais responde.               |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "0.10"
#property description "Blue Hawk 0.10 (teste): rompimento de topo/fundo de swing do H1 com stop, alvo e stop móvel em ATR."

#include <Trade\Trade.mqh>

input group "Sinal (sempre no H1)"
input int    InpPivo            = 10;    // Velas de cada lado que definem o topo/fundo de swing
input int    InpOlhar           = 200;   // Quantas velas H1 olhar para trás
input int    InpATRPeriodo      = 14;    // Períodos do ATR
input double InpDistATR         = 0.0;   // Distância da ordem além do nível, em ATR (negativo = antes do nível)
input bool   InpCompras         = true;  // Operar compras
input bool   InpVendas          = true;  // Operar vendas

input group "Stop, alvo e risco"
input double InpStopATR         = 1.0;   // Stop = X vezes o ATR
input double InpAlvoATR         = 3.0;   // Alvo = X vezes o ATR
input double InpTrailInicioATR  = 0.25;  // Stop móvel começa depois de X ATR a favor (0 = desliga)
input double InpTrailDistATR    = 0.25;  // Stop móvel fica a X ATR do melhor preço
input double InpTrailPassoATR   = 0.02;  // Só move o stop quando melhora pelo menos X ATR
input double InpRiscoPct        = 0.5;   // % do saldo perdido se o stop for atingido
input double InpLoteMaxOrdem    = 5.0;   // Lote máximo por ordem

input group "Travas"
input double InpPerdaDiariaPct  = 3.0;   // Perda do dia (%) que fecha tudo e pausa até amanhã (0 = desliga)
input int    InpSpreadMaxPontos = 80;    // Não coloca ordem com spread acima disto (pontos)
input int    InpHoraInicio      = 1;     // Hora do servidor a partir da qual pode ter ordem
input int    InpHoraFim         = 23;    // Hora do servidor em que cancela as ordens
input int    InpHoraSexta       = 22;    // Hora do servidor para cancelar e fechar tudo na sexta
input ulong  InpMagic           = 20261227; // Número mágico

input group "Registro"
input bool   InpRegistroCSV     = true;  // Gravar cada ação em CSV (fora do Testador)
input string InpRotulo          = "";    // Nome do teste: no Testador grava a lista de operações com este nome

#define VERSAO "0.10"
#define PFX    "HAWK_"

CTrade   trade;
int      hATR = INVALID_HANDLE;
datetime ultimaVela = 0;
double   melhor = 0.0;          // melhor preço desde a entrada
ulong    posAtual = 0;
bool     pausado = false;
double   atrPos = 0.0;          // ATR do H1 quando a ordem da posição aberta foi colocada
double   diaRef = 0.0, eqDia = 0.0;   // dia do servidor e patrimônio no início dele
bool     pausaDia = false;      // perda do dia atingida

//+------------------------------------------------------------------+
string NomeGV(string c) { return(PFX + (string)InpMagic + "_" + _Symbol + "_" + c); }
void   GVSet(string c, double v) { GlobalVariableSet(NomeGV(c), v); }
double GVGet(string c, double padrao) { return(GlobalVariableCheck(NomeGV(c)) ? GlobalVariableGet(NomeGV(c)) : padrao); }

void Registrar(string evento, int lado, double lote, double preco, string detalhe)
{
   if(MQLInfoInteger(MQL_TESTER)) return;      // no Testador a lista de operações sai no fim (OnTester)
   string ladoTxt = (lado == 0) ? "compra" : (lado == 1 ? "venda" : "-");
   PrintFormat("BlueHawk: %s %s %.2f @ %s %s", evento, ladoTxt, lote, DoubleToString(preco, _Digits), detalhe);
   if(!InpRegistroCSV) return;
   string nome = "MesaTrading\\BlueHawk_" + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ".csv";
   int h = FileOpen(nome, FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, ';');
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0)
      FileWrite(h, "horario_servidor", "evento", "lado", "lote", "preco", "saldo", "patrimonio", "detalhe");
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), evento, ladoTxt, DoubleToString(lote, 2),
             DoubleToString(preco, _Digits), DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2),
             DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2), detalhe);
   FileClose(h);
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpPivo < 1 || InpOlhar < 2 * InpPivo + 2 || InpATRPeriodo < 2 || InpStopATR <= 0 || InpAlvoATR <= 0 ||
      InpTrailInicioATR < 0 || InpTrailDistATR <= 0 || InpTrailPassoATR < 0 || InpRiscoPct <= 0 || InpRiscoPct > 5 ||
      InpHoraInicio < 0 || InpHoraFim > 24 || InpHoraInicio >= InpHoraFim)
   {
      Print("BlueHawk: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   hATR = iATR(_Symbol, PERIOD_H1, InpATRPeriodo);
   if(hATR == INVALID_HANDLE) { Print("BlueHawk: não consegui criar o ATR."); return(INIT_FAILED); }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(50);
   ultimaVela = 0;
   diaRef = GVGet("dia", 0); eqDia = GVGet("eqDia", 0); pausaDia = GVGet("pausa", 0) > 0;
   Registrar("inicio", -1, 0, 0, "versao " + VERSAO);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   Comment("");
}

//+------------------------------------------------------------------+
//| Ordens e posições do robô                                        |
//+------------------------------------------------------------------+
ulong MinhaPosicao()     // deixa a posição selecionada
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == (long)InpMagic)
         return(tk);
   }
   return(0);
}

ulong MinhaOrdem(ENUM_ORDER_TYPE tipo)     // deixa a ordem selecionada
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong tk = OrderGetTicket(i);
      if(tk > 0 && OrderGetString(ORDER_SYMBOL) == _Symbol && OrderGetInteger(ORDER_MAGIC) == (long)InpMagic &&
         OrderGetInteger(ORDER_TYPE) == (long)tipo) return(tk);
   }
   return(0);
}

void CancelarOrdens()
{
   ulong tk = MinhaOrdem(ORDER_TYPE_BUY_STOP);
   if(tk > 0) trade.OrderDelete(tk);
   tk = MinhaOrdem(ORDER_TYPE_SELL_STOP);
   if(tk > 0) trade.OrderDelete(tk);
}

void FecharTudo(string motivo)
{
   CancelarOrdens();
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != (long)InpMagic) continue;
      if(!trade.PositionClose(tk)) Registrar("falha_fechar", -1, 0, 0, motivo + ": " + trade.ResultRetcodeDescription());
   }
}

double ATR()
{
   double b[];
   if(CopyBuffer(hATR, 0, 1, 1, b) != 1) return(0.0);
   return(b[0]);
}

double Lote(double dist)
{
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double passo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(tv <= 0 || ts <= 0 || dist <= 0) return(0.0);
   if(passo <= 0) passo = 0.01;
   double l = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoPct / 100.0 / (dist * tv / ts);
   l = MathMin(l, MathMin(InpLoteMaxOrdem, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)));
   l = MathFloor(l / passo + 1e-9) * passo;
   return(l < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN) ? 0.0 : l);
}

//+------------------------------------------------------------------+
//| Topo/fundo de swing mais próximo ainda não rompido (0 = nenhum)  |
//+------------------------------------------------------------------+
bool Niveis(double &topo, double &fundo)
{
   topo = 0; fundo = 0;
   double hi[], lo[], c[];
   int n = InpOlhar + InpPivo;
   if(CopyHigh(_Symbol, PERIOD_H1, 1, n, hi) != n || CopyLow(_Symbol, PERIOD_H1, 1, n, lo) != n ||
      CopyClose(_Symbol, PERIOD_H1, 1, 1, c) != 1) return(false);     // [n-1] = última vela fechada
   double mx = -DBL_MAX, mn = DBL_MAX;
   for(int j = n - 1; j >= InpPivo && (topo == 0 || fundo == 0); j--)
   {
      if(j <= n - 1 - InpPivo)
      {
         if(topo == 0 && hi[j] > mx && hi[j] > c[0])
         {
            bool ok = true;
            for(int q = 1; q <= InpPivo && ok; q++) if(hi[j - q] > hi[j]) ok = false;
            if(ok) topo = hi[j];
         }
         if(fundo == 0 && lo[j] < mn && lo[j] < c[0])
         {
            bool ok = true;
            for(int q = 1; q <= InpPivo && ok; q++) if(lo[j - q] < lo[j]) ok = false;
            if(ok) fundo = lo[j];
         }
      }
      mx = MathMax(mx, hi[j]);
      mn = MathMin(mn, lo[j]);
   }
   return(true);
}

//+------------------------------------------------------------------+
//| Coloca, troca ou mantém a ordem de um lado                       |
//+------------------------------------------------------------------+
void AcertarOrdem(int dir, double nivel, double atr)
{
   ENUM_ORDER_TYPE tipo = (dir == 1) ? ORDER_TYPE_BUY_STOP : ORDER_TYPE_SELL_STOP;
   string lado = (dir == 1) ? "C" : "V";
   ulong tk = MinhaOrdem(tipo);
   bool querer = nivel > 0 && atr > 0 && MathAbs(nivel - GVGet("usado" + lado, 0)) > _Point / 2 && (dir == 1 ? InpCompras : InpVendas);
   if(tk > 0)
   {
      if(querer && MathAbs(GVGet("nivel" + lado, 0) - nivel) < _Point / 2) return;   // mesmo nível: mantém como está
      if(!trade.OrderDelete(tk)) return;
   }
   if(!querer) return;
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID), ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), spr = ask - bid;
   if(spr / _Point > InpSpreadMaxPontos) return;
   double preco = NormalizeDouble(nivel + dir * InpDistATR * atr + (dir == 1 ? spr : 0), _Digits);
   double minimo = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if((dir == 1 && preco - ask <= minimo) || (dir == -1 && bid - preco <= minimo)) return;   // já está em cima do nível
   double dist = InpStopATR * atr;
   double sl = NormalizeDouble(preco - dir * dist, _Digits), tp = NormalizeDouble(preco + dir * InpAlvoATR * atr, _Digits);
   double lote = Lote(dist);
   if(lote <= 0) { Registrar("sem_lote", dir == 1 ? 0 : 1, 0, preco, "saldo pequeno para o stop"); return; }
   bool ok = (dir == 1) ? trade.BuyStop(lote, preco, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "BlueHawk " + VERSAO)
                        : trade.SellStop(lote, preco, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "BlueHawk " + VERSAO);
   if(!ok) { Registrar("recusada", dir == 1 ? 0 : 1, lote, preco, trade.ResultRetcodeDescription()); return; }
   GVSet("nivel" + lado, nivel);
   GVSet("atr" + lado, atr);
}

//+------------------------------------------------------------------+
//| Stop móvel                                                       |
//+------------------------------------------------------------------+
void CuidarPosicao(ulong tk)
{
   int dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   string lado = (dir == 1) ? "C" : "V";
   double entrada = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
   double preco = (dir == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(tk != posAtual)          // posição nova (ou robô reiniciado)
   {
      posAtual = tk;
      melhor = preco;
      atrPos = GVGet("atr" + lado, 0);
      GVSet("usado" + lado, GVGet("nivel" + lado, 0));
      CancelarOrdens();
      if(!PositionSelectByTicket(tk)) return;
   }
   if((preco - melhor) * dir > 0) melhor = preco;
   double atr = atrPos;
   if(InpTrailInicioATR <= 0 || atr <= 0 || (melhor - entrada) * dir < InpTrailInicioATR * atr) return;
   double novo = NormalizeDouble(melhor - dir * InpTrailDistATR * atr, _Digits);
   if(sl > 0 && (novo - sl) * dir < MathMax(InpTrailPassoATR * atr, _Point)) return;
   double minimo = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if((preco - novo) * dir <= minimo)
   {
      if((preco - novo) * dir <= 0) trade.PositionClose(tk);     // já passou do stop que deveria existir
      return;
   }
   if(!trade.PositionModify(tk, novo, tp)) Registrar("falha_stop", dir == 1 ? 0 : 1, 0, novo, trade.ResultRetcodeDescription());
}

bool PerdaDoDia()
{
   if(InpPerdaDiariaPct <= 0) return(false);
   double hoje = (double)(TimeCurrent() - TimeCurrent() % 86400), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(diaRef != hoje)
   {
      diaRef = hoje; eqDia = eq; pausaDia = false;
      GVSet("dia", hoje); GVSet("eqDia", eq); GVSet("pausa", 0);
   }
   if(pausaDia) return(true);
   if(eq > eqDia * (1.0 - InpPerdaDiariaPct / 100.0)) return(false);
   pausaDia = true;
   GVSet("pausa", 1);
   Registrar("pausou", -1, 0, 0, "perda do dia");
   return(true);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlDateTime d;
   TimeToStruct(TimeCurrent(), d);
   bool perda = PerdaDoDia();
   if(perda || (d.day_of_week == 5 && d.hour >= InpHoraSexta) || d.day_of_week == 6 || d.day_of_week == 0)
   {
      if(!pausado || MinhaPosicao() > 0) FecharTudo(perda ? "perda do dia" : "sexta");
      pausado = true;
      return;
   }
   if(pausado) { pausado = false; ultimaVela = 0; }

   ulong tk = MinhaPosicao();
   if(tk > 0) { CuidarPosicao(tk); return; }
   if(posAtual != 0) { posAtual = 0; ultimaVela = 0; }          // acabou de fechar: refaz as ordens já

   if(d.hour < InpHoraInicio || d.hour >= InpHoraFim)
   {
      if(ultimaVela != 0) { CancelarOrdens(); ultimaVela = 0; }
      return;
   }
   datetime vela = iTime(_Symbol, PERIOD_H1, 0);
   if(vela == 0 || vela == ultimaVela) return;
   double topo, fundo, atr = ATR();
   if(atr <= 0 || !Niveis(topo, fundo)) return;
   ultimaVela = vela;
   AcertarOrdem(1, topo, atr);
   AcertarOrdem(-1, fundo, atr);
}

//+------------------------------------------------------------------+
//| Registro de entradas e saídas (fora do Testador)                 |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &tr, const MqlTradeRequest &req, const MqlTradeResult &res)
{
   if(tr.type != TRADE_TRANSACTION_DEAL_ADD || MQLInfoInteger(MQL_TESTER)) return;
   if(!HistoryDealSelect(tr.deal)) return;
   if(HistoryDealGetString(tr.deal, DEAL_SYMBOL) != _Symbol || HistoryDealGetInteger(tr.deal, DEAL_MAGIC) != (long)InpMagic) return;
   bool compra = HistoryDealGetInteger(tr.deal, DEAL_TYPE) == DEAL_TYPE_BUY;
   double lote = HistoryDealGetDouble(tr.deal, DEAL_VOLUME), preco = HistoryDealGetDouble(tr.deal, DEAL_PRICE);
   string pos = "; pos " + (string)HistoryDealGetInteger(tr.deal, DEAL_POSITION_ID);
   if(HistoryDealGetInteger(tr.deal, DEAL_ENTRY) == DEAL_ENTRY_IN)
   {
      double sl = HistoryDealGetDouble(tr.deal, DEAL_SL), tp = HistoryDealGetDouble(tr.deal, DEAL_TP);
      Registrar("entrada", compra ? 0 : 1, lote, preco, "stop " + DoubleToString(sl, _Digits) + " alvo " + DoubleToString(tp, _Digits) +
                " risco " + DoubleToString(MathAbs(preco - sl), _Digits) + pos);
      return;
   }
   long rz = HistoryDealGetInteger(tr.deal, DEAL_REASON);
   Registrar("fechou", compra ? 1 : 0, lote, preco, (rz == DEAL_REASON_TP ? "alvo" : (rz == DEAL_REASON_SL ? "stop" : "robo")) +
             "; resultado " + DoubleToString(HistoryDealGetDouble(tr.deal, DEAL_PROFIT), 2) +
             "; swap " + DoubleToString(HistoryDealGetDouble(tr.deal, DEAL_SWAP), 2) +
             "; comissao " + DoubleToString(HistoryDealGetDouble(tr.deal, DEAL_COMMISSION), 2) + pos);
}

//+------------------------------------------------------------------+
//| Testador: grava a lista de operações e devolve o fator de lucro  |
//| com cada operação US$ 0,50 por onça pior (critério "Custom max") |
//+------------------------------------------------------------------+
double OnTester()
{
   if(!HistorySelect(0, TimeCurrent() + 86400)) return(0.0);
   int h = INVALID_HANDLE;
   if(InpRotulo != "")
   {
      h = FileOpen("MesaTrading\\testes_BlueHawk\\" + InpRotulo + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ';');
      if(h != INVALID_HANDLE)
         FileWrite(h, "entrada", "saida", "lado", "lote", "pedido", "preco_ent", "stop_ini", "preco_sai", "motivo", "bruto", "comissao", "swap", "saldo");
   }
   double ganho = 0, perda = 0, saldo = TesterStatistics(STAT_INITIAL_DEPOSIT);
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong sd = HistoryDealGetTicket(i);
      if(sd == 0 || HistoryDealGetInteger(sd, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
      long pid = HistoryDealGetInteger(sd, DEAL_POSITION_ID);
      ulong ed = 0;
      for(int k = i - 1; k >= 0 && ed == 0; k--)
      {
         ulong x = HistoryDealGetTicket(k);
         if(HistoryDealGetInteger(x, DEAL_POSITION_ID) == pid && HistoryDealGetInteger(x, DEAL_ENTRY) == DEAL_ENTRY_IN) ed = x;
      }
      if(ed == 0) continue;
      double lote = HistoryDealGetDouble(sd, DEAL_VOLUME), bruto = HistoryDealGetDouble(sd, DEAL_PROFIT);
      double com = HistoryDealGetDouble(sd, DEAL_COMMISSION) + HistoryDealGetDouble(ed, DEAL_COMMISSION);
      double swap = HistoryDealGetDouble(sd, DEAL_SWAP);
      saldo += bruto + com + swap;
      double oz = (bruto + com + swap) / (lote * SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE)) - 0.5;
      if(oz > 0) ganho += oz; else perda -= oz;
      if(h == INVALID_HANDLE) continue;
      ulong oe = (ulong)HistoryDealGetInteger(ed, DEAL_ORDER);
      FileWrite(h, TimeToString((datetime)HistoryDealGetInteger(ed, DEAL_TIME), TIME_DATE | TIME_SECONDS),
                TimeToString((datetime)HistoryDealGetInteger(sd, DEAL_TIME), TIME_DATE | TIME_SECONDS),
                HistoryDealGetInteger(ed, DEAL_TYPE) == DEAL_TYPE_BUY ? "compra" : "venda", DoubleToString(lote, 2),
                DoubleToString(HistoryOrderGetDouble(oe, ORDER_PRICE_OPEN), _Digits), DoubleToString(HistoryDealGetDouble(ed, DEAL_PRICE), _Digits),
                DoubleToString(HistoryOrderGetDouble(oe, ORDER_SL), _Digits), DoubleToString(HistoryDealGetDouble(sd, DEAL_PRICE), _Digits),
                EnumToString((ENUM_DEAL_REASON)HistoryDealGetInteger(sd, DEAL_REASON)), DoubleToString(bruto, 2),
                DoubleToString(com, 2), DoubleToString(swap, 2), DoubleToString(saldo, 2));
   }
   if(h != INVALID_HANDLE) FileClose(h);
   return(perda > 0 ? ganho / perda : 0.0);
}
//+------------------------------------------------------------------+
