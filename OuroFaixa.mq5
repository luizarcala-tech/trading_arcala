//+------------------------------------------------------------------+
//| OuroFaixa.mq5                                                    |
//| Rompimento da faixa da madrugada no ouro (XAUUSD).               |
//| Cada ordem já sai com stop loss e take profit fixos.             |
//| Sem grade, sem martingale, no máximo 1 operação por dia.         |
//|                                                                  |
//| Regra (testada em tools/pesquisa_ouro.py com dados de 2026):     |
//|  1. Marca a máxima e a mínima das velas de M5 entre 1h e 9h      |
//|     (hora do servidor da corretora).                             |
//|  2. Das 9h às 18h, na primeira vela de M5 que fechar acima da    |
//|     máxima compra; abaixo da mínima vende. Só a primeira quebra  |
//|     do dia conta.                                                |
//|  3. Stop = metade da largura da faixa. Alvo = 2 vezes o stop.    |
//|  4. Lote calculado para perder no máximo 0,5% do saldo no stop.  |
//|  5. Se ainda estiver aberta, fecha às 23h50.                     |
//|                                                                  |
//| ATENÇÃO: em 2026 ganhou, mas no histórico de mai/2011 a jun/2018 |
//| (tools/historico_ouro.py) perdeu em 6 de 8 anos (PF 0,86).       |
//| Não use com dinheiro real. Ainda não foi compilado num MT5 real. |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "1.00"
#property description "Rompimento da faixa da madrugada no ouro, com SL e TP fixos em cada ordem."

#include <Trade\Trade.mqh>

input group "Faixa (hora do servidor da corretora)"
input int    InpHoraInicioFaixa   = 1;    // Início da faixa (hora)
input int    InpHoraFimFaixa      = 9;    // Fim da faixa e início das entradas (hora)
input int    InpHoraLimiteEntrada = 18;   // Última hora para entrar
input int    InpHoraFechamento    = 23;   // Hora de fechar o que estiver aberto
input int    InpMinutoFechamento  = 50;   // Minuto de fechar o que estiver aberto

input group "Stop, alvo e risco"
input double InpFracaoStop        = 0.5;  // Stop = fração da largura da faixa
input double InpAlvoR             = 2.0;  // Alvo = quantas vezes o stop
input double InpRiscoPct          = 0.5;  // % do saldo arriscado por operação
input double InpPerdaDiariaPct    = 2.0;  // Não entra se o dia já perdeu esta % do saldo
input double InpLarguraMin        = 0.0;  // Largura mínima da faixa em preço (0 = sem limite)
input double InpLarguraMax        = 0.0;  // Largura máxima da faixa em preço (0 = sem limite)
input int    InpSpreadMaxPontos   = 80;   // Não entra com spread acima disto (pontos)

input group "Outros"
input ulong  InpMagic             = 20261216; // Número mágico das ordens

CTrade   trade;
datetime ultimaBarra = 0;
datetime diaEncerrado = 0;   // dia em que a primeira quebra já aconteceu

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpHoraInicioFaixa < 0 || InpHoraInicioFaixa >= InpHoraFimFaixa ||
      InpHoraFimFaixa >= InpHoraLimiteEntrada || InpHoraLimiteEntrada > 24 ||
      InpFracaoStop <= 0 || InpAlvoR <= 0 || InpRiscoPct <= 0)
   {
      Print("OuroFaixa: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
datetime InicioDoDia(datetime t) { return(t - (t % 86400)); }

int HoraDe(datetime t)
{
   MqlDateTime s;
   TimeToStruct(t, s);
   return(s.hour);
}

bool MinhaPosicao(ulong ticket)
{
   if(!PositionSelectByTicket(ticket)) return(false);
   return(PositionGetString(POSITION_SYMBOL) == _Symbol &&
          PositionGetInteger(POSITION_MAGIC) == (long)InpMagic);
}

bool TemPosicao()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && MinhaPosicao(tk)) return(true);
   }
   return(false);
}

void FecharTudo()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && MinhaPosicao(tk))
         if(!trade.PositionClose(tk))
            Print("OuroFaixa: falha ao fechar ", tk, ": ", trade.ResultRetcodeDescription());
   }
}

// Resultado das operações deste robô hoje, e se já houve entrada hoje
double ResultadoHoje(bool &jaEntrou)
{
   jaEntrou = false;
   datetime ini = InicioDoDia(TimeCurrent());
   if(!HistorySelect(ini, TimeCurrent() + 60)) return(0.0);
   double soma = 0.0;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) jaEntrou = true;
      soma += HistoryDealGetDouble(d, DEAL_PROFIT) +
              HistoryDealGetDouble(d, DEAL_SWAP) +
              HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
   return(soma);
}

// Máxima e mínima das velas de M5 da faixa do dia
bool Faixa(datetime dia, double &hi, double &lo)
{
   MqlRates r[];
   datetime de  = dia + InpHoraInicioFaixa * 3600;
   datetime ate = dia + InpHoraFimFaixa * 3600 - 1;
   int n = CopyRates(_Symbol, PERIOD_M5, de, ate, r);
   if(n < 6) return(false);
   hi = r[0].high;
   lo = r[0].low;
   for(int i = 1; i < n; i++)
   {
      if(r[i].high > hi) hi = r[i].high;
      if(r[i].low  < lo) lo = r[i].low;
   }
   return(true);
}

// Primeira vela de M5 do dia (depois da faixa) que fechou fora dela.
// Devolve 1 (acima), -1 (abaixo) ou 0, e o horário dessa vela.
int PrimeiraQuebra(datetime dia, datetime ateVela, double hi, double lo, datetime &quando)
{
   MqlRates r[];
   datetime de = dia + InpHoraFimFaixa * 3600;
   quando = 0;
   if(ateVela < de) return(0);
   int n = CopyRates(_Symbol, PERIOD_M5, de, ateVela, r);
   for(int i = 0; i < n; i++)
   {
      if(r[i].close > hi) { quando = r[i].time; return(1);  }
      if(r[i].close < lo) { quando = r[i].time; return(-1); }
   }
   return(0);
}

// Lote para perder InpRiscoPct do saldo se o stop for atingido
double Lote(int lado, double preco, double distStop)
{
   double perda = 0.0;
   ENUM_ORDER_TYPE tipo = (lado == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double saida = (lado == 1) ? preco - distStop : preco + distStop;
   if(!OrderCalcProfit(tipo, _Symbol, 1.0, preco, saida, perda)) return(0.0);
   perda = MathAbs(perda);
   if(perda <= 0.0) return(0.0);

   double risco = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoPct / 100.0;
   double passo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(passo <= 0.0) return(0.0);

   double lote = MathFloor((risco / perda) / passo) * passo;
   if(lote < vmin)
   {
      Print("OuroFaixa: o lote mínimo arriscaria mais que ", InpRiscoPct, "% do saldo. Sem entrada hoje.");
      return(0.0);
   }
   if(lote > vmax) lote = vmax;
   int casas = (int)MathMax(0, MathRound(-MathLog10(passo)));
   return(NormalizeDouble(lote, casas));
}

//+------------------------------------------------------------------+
void OnTick()
{
   // 1. Fecha no fim do dia
   MqlDateTime agora;
   TimeToStruct(TimeCurrent(), agora);
   if(agora.hour > InpHoraFechamento ||
      (agora.hour == InpHoraFechamento && agora.min >= InpMinutoFechamento))
   {
      if(TemPosicao()) FecharTudo();
      return;
   }

   // 2. Só decide uma vez por vela nova de M5
   datetime barra = iTime(_Symbol, PERIOD_M5, 0);
   if(barra == 0 || barra == ultimaBarra) return;
   ultimaBarra = barra;

   datetime tFech = iTime(_Symbol, PERIOD_M5, 1);
   if(tFech == 0) return;
   datetime dia = InicioDoDia(tFech);
   if(InicioDoDia(barra) != dia) return;          // virou o dia
   if(dia == diaEncerrado) return;
   int h = HoraDe(tFech);
   if(h < InpHoraFimFaixa || h >= InpHoraLimiteEntrada) return;
   if(TemPosicao()) return;

   double hi, lo;
   if(!Faixa(dia, hi, lo)) return;
   double largura = hi - lo;

   datetime quando;
   int lado = PrimeiraQuebra(dia, tFech, hi, lo, quando);
   if(lado == 0) return;
   diaEncerrado = dia;                               // só a primeira quebra conta
   if(quando != tFech) return;                       // a quebra foi antes (robô ligado depois)

   // 3. Filtros
   bool jaEntrou;
   double hoje = ResultadoHoje(jaEntrou);
   if(jaEntrou) return;
   if(hoje <= -AccountInfoDouble(ACCOUNT_BALANCE) * InpPerdaDiariaPct / 100.0) return;
   if(InpLarguraMin > 0.0 && largura < InpLarguraMin) return;
   if(InpLarguraMax > 0.0 && largura > InpLarguraMax) return;
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpSpreadMaxPontos)
   {
      Print("OuroFaixa: spread alto, sem entrada hoje.");
      return;
   }

   // 4. Ordem com SL e TP
   double dist  = InpFracaoStop * largura;
   double preco = (lado == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK)
                              : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(preco - lado * dist, _Digits);
   double tp = NormalizeDouble(preco + lado * InpAlvoR * dist, _Digits);
   double minimo = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if(dist <= minimo) return;

   double lote = Lote(lado, preco, dist);
   if(lote <= 0.0) return;

   bool ok = (lado == 1) ? trade.Buy(lote, _Symbol, preco, sl, tp, "OuroFaixa compra")
                         : trade.Sell(lote, _Symbol, preco, sl, tp, "OuroFaixa venda");
   if(!ok)
      Print("OuroFaixa: ordem recusada: ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
}
//+------------------------------------------------------------------+
