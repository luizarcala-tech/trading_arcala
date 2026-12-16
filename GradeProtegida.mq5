//+------------------------------------------------------------------+
//| GradeProtegida.mq5                                               |
//| Grade no ouro (XAUUSD) com a lógica de cesta do RedDragon,       |
//| mas com o risco limitado.                                        |
//|                                                                  |
//| O que ficou do RedDragon:                                        |
//|  - Abre uma cesta de compra e uma de venda, independentes        |
//|    (precisa de conta "hedging").                                 |
//|  - Se o preço anda contra, abre mais uma ordem a cada "passo".   |
//|  - A cesta inteira fecha junto num alvo contado a partir do      |
//|    preço médio.                                                  |
//|  - Filtro opcional de RSI em H2 (20/80), como no original.       |
//|                                                                  |
//| O que mudou:                                                     |
//|  1. Máximo de 5 níveis (o original ia até 40).                   |
//|  2. Multiplicador 1,0 (o original usava 1,59).                   |
//|  3. Passo e alvo medidos em ATR de H1, não em pips fixos.        |
//|  4. Stop da cesta inteira um passo depois do último nível, já    |
//|     gravado como SL em cada ordem, no servidor.                  |
//|  5. Lote calculado para que o stop da cesta custe no máximo      |
//|     InpRiscoCestaPct do saldo. Se o lote mínimo da corretora     |
//|     passar desse risco, o robô NÃO abre (não arredonda para      |
//|     cima).                                                       |
//|  6. Proteção de equity: fecha tudo se o patrimônio cair          |
//|     InpProtecaoEquityPct abaixo do saldo.                        |
//|  7. Só abre compra acima da EMA 200 de H1 (venda abaixo) e não   |
//|     abre com ATR acima de 2x a mediana dos últimos 20 dias.      |
//|  8. Fecha tudo na sexta às 20h do servidor.                      |
//|                                                                  |
//| RESULTADO DO TESTE (tools/pesquisa_grade.py, 1% por cesta):      |
//|  - Ticks Dukascopy mai/2011-jun/2018: perdeu em 7 de 8 anos,     |
//|    -16% no total, queda máxima 18%, nenhuma quebra.              |
//|  - 2026 (M5 do MT5): +0,4%, praticamente zero.                   |
//|  - Acerta ~83% das cestas, mas o fator de lucro fica perto de    |
//|    0,8: as poucas cestas stopadas apagam os ganhos.              |
//|  - Nenhuma das 768 variantes testadas ganhou em 2011-2014.       |
//| O risco de zerar a conta caiu de quase certo para perto de zero, |
//| mas NÃO há vantagem comprovada. Não use com dinheiro real.       |
//| Ainda não foi compilado num MT5 real.                            |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "1.00"
#property description "Grade estilo RedDragon com stop da cesta, lote pelo risco e proteção de equity."

#include <Trade\Trade.mqh>

input group "Grade"
input int    InpNiveis            = 5;     // Máximo de ordens por cesta (por lado)
input double InpMultiplicador     = 1.0;   // Multiplicador do lote a cada nível (1,0 = sem martingale)
input double InpPassoATR          = 3.0;   // Distância entre níveis, em ATR(14) de H1
input double InpAlvoATR           = 2.0;   // Alvo da cesta a partir do preço médio, em ATR(14) de H1
input bool   InpCompras           = true;  // Abrir cestas de compra
input bool   InpVendas            = true;  // Abrir cestas de venda

input group "Risco"
input double InpRiscoCestaPct     = 1.0;   // % do saldo perdido se o stop da cesta for atingido
input double InpProtecaoEquityPct = 5.0;   // Fecha tudo se o patrimônio cair esta % abaixo do saldo (0 = desliga)
input int    InpSpreadMaxPontos   = 80;    // Não abre ordens com spread acima disto (pontos)
input double InpLoteMaxOrdem      = 5.0;   // Lote máximo por ordem (trava de segurança)

input group "Filtros"
input bool   InpFiltroTendencia   = true;  // Compra só acima da EMA 200 de H1; venda só abaixo
input double InpFiltroVolatilidade= 2.0;   // Não abre se ATR > X vezes a mediana de 20 dias (0 = desliga)
input bool   InpFiltroRSI         = false; // Filtro RSI(14) de H2 do RedDragon: não compra >80, não vende <20
input bool   InpFecharSexta       = true;  // Fecha tudo na sexta-feira
input int    InpHoraSexta         = 20;    // Hora do servidor para fechar na sexta (e não abrir depois das 18h)

input group "Outros"
input ulong  InpMagic             = 20261217; // Número mágico das ordens

CTrade trade;
int    hATR = INVALID_HANDLE, hEMA = INVALID_HANDLE, hRSI = INVALID_HANDLE;
datetime ultimoAvisoLote = 0;

// Dados de cada cesta: 0 = compra, 1 = venda. Ficam também em variáveis
// globais do terminal para sobreviver a um reinício do MT5.
double passoCesta[2], stopCesta[2], alvoDist[2], lote0[2];

//+------------------------------------------------------------------+
string NomeGV(int lado, string campo)
{
   return("GP_" + (string)InpMagic + "_" + _Symbol + "_" + (string)lado + "_" + campo);
}

void SalvarCesta(int lado)
{
   GlobalVariableSet(NomeGV(lado, "passo"), passoCesta[lado]);
   GlobalVariableSet(NomeGV(lado, "stop"),  stopCesta[lado]);
   GlobalVariableSet(NomeGV(lado, "alvo"),  alvoDist[lado]);
   GlobalVariableSet(NomeGV(lado, "lote"),  lote0[lado]);
}

bool LerCesta(int lado)
{
   if(!GlobalVariableCheck(NomeGV(lado, "passo"))) return(false);
   passoCesta[lado] = GlobalVariableGet(NomeGV(lado, "passo"));
   stopCesta[lado]  = GlobalVariableGet(NomeGV(lado, "stop"));
   alvoDist[lado]   = GlobalVariableGet(NomeGV(lado, "alvo"));
   lote0[lado]      = GlobalVariableGet(NomeGV(lado, "lote"));
   return(passoCesta[lado] > 0);
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpNiveis < 1 || InpNiveis > 20 || InpMultiplicador < 1.0 || InpMultiplicador > 2.0 ||
      InpPassoATR <= 0 || InpAlvoATR <= 0 || InpRiscoCestaPct <= 0 || InpRiscoCestaPct > 10)
   {
      Print("GradeProtegida: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Print("GradeProtegida: a conta precisa ser do tipo hedging (compra e venda ao mesmo tempo).");
      return(INIT_FAILED);
   }
   hATR = iATR(_Symbol, PERIOD_H1, 14);
   hEMA = iMA(_Symbol, PERIOD_H1, 200, 0, MODE_EMA, PRICE_CLOSE);
   hRSI = iRSI(_Symbol, PERIOD_H2, 14, PRICE_CLOSE);
   if(hATR == INVALID_HANDLE || hEMA == INVALID_HANDLE || hRSI == INVALID_HANDLE)
   {
      Print("GradeProtegida: não consegui criar os indicadores.");
      return(INIT_FAILED);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   for(int s = 0; s < 2; s++) LerCesta(s);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   if(hEMA != INVALID_HANDLE) IndicatorRelease(hEMA);
   if(hRSI != INVALID_HANDLE) IndicatorRelease(hRSI);
}

//+------------------------------------------------------------------+
bool MinhaPosicao(ulong ticket)
{
   if(!PositionSelectByTicket(ticket)) return(false);
   return(PositionGetString(POSITION_SYMBOL) == _Symbol &&
          PositionGetInteger(POSITION_MAGIC) == (long)InpMagic);
}

int LadoDaPosicao()
{
   return(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 0 : 1);
}

// Conta as ordens do lado e devolve volume total, preço médio e o nível mais distante
int Cesta(int lado, double &volume, double &medio, double &extremo, double &ultimoLote)
{
   int n = 0;
   double somaPV = 0.0;
   volume = 0.0; medio = 0.0; extremo = 0.0; ultimoLote = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk) || LadoDaPosicao() != lado) continue;
      double v = PositionGetDouble(POSITION_VOLUME);
      double p = PositionGetDouble(POSITION_PRICE_OPEN);
      if(n == 0 || (lado == 0 && p < extremo) || (lado == 1 && p > extremo))
      {
         extremo = p;
         ultimoLote = v;
      }
      volume += v;
      somaPV += v * p;
      n++;
   }
   if(volume > 0) medio = somaPV / volume;
   return(n);
}

void FecharLado(int lado)   // lado = -1 fecha os dois
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk)) continue;
      if(lado >= 0 && LadoDaPosicao() != lado) continue;
      if(!trade.PositionClose(tk))
         Print("GradeProtegida: falha ao fechar ", tk, ": ", trade.ResultRetcodeDescription());
   }
}

// Põe o mesmo SL (stop da cesta) e o mesmo TP (médio ± alvo) em todas as ordens do lado
void AjustarSLTP(int lado, double medio)
{
   double tp = NormalizeDouble(lado == 0 ? medio + alvoDist[lado] : medio - alvoDist[lado], _Digits);
   double sl = NormalizeDouble(stopCesta[lado], _Digits);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk) || LadoDaPosicao() != lado) continue;
      double slAtual = PositionGetDouble(POSITION_SL);
      double tpAtual = PositionGetDouble(POSITION_TP);
      if(MathAbs(slAtual - sl) < _Point && MathAbs(tpAtual - tp) < _Point) continue;
      if(!trade.PositionModify(tk, sl, tp))
         Print("GradeProtegida: falha ao ajustar SL/TP de ", tk, ": ", trade.ResultRetcodeDescription());
   }
}

//+------------------------------------------------------------------+
double Buffer(int handle, int shift)
{
   double b[];
   if(CopyBuffer(handle, 0, shift, 1, b) != 1) return(0.0);
   return(b[0]);
}

double MedianaATR()
{
   double b[];
   int n = CopyBuffer(hATR, 0, 1, 480, b);   // 480 horas = 20 dias de pregão
   if(n < 120) return(0.0);
   ArraySort(b);
   return(n % 2 == 1 ? b[n / 2] : 0.5 * (b[n / 2 - 1] + b[n / 2]));
}

double AjustarLote(double lote)
{
   double passo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(passo <= 0) passo = 0.01;
   return(MathFloor(lote / passo + 1e-9) * passo);
}

// Lote do primeiro nível para que o stop da cesta custe InpRiscoCestaPct do saldo
double LoteInicial(double passo)
{
   double tickValor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0 || passo <= 0) return(0.0);
   double valorPorUnidade = tickValor / tickTam;   // dinheiro por 1,0 de preço com 1 lote
   double soma = 0.0;
   for(int k = 0; k < InpNiveis; k++) soma += MathPow(InpMultiplicador, k) * (InpNiveis - k);
   double risco = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoCestaPct / 100.0;
   return(risco / (valorPorUnidade * soma * passo));
}

bool PodeAbrirCesta(int lado, double atr)
{
   if(lado == 0 && !InpCompras) return(false);
   if(lado == 1 && !InpVendas)  return(false);
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(InpFecharSexta && t.day_of_week == 5 && t.hour >= 18) return(false);
   if(InpFecharSexta && t.day_of_week == 6) return(false);
   if(InpFiltroTendencia)
   {
      double ema = Buffer(hEMA, 1);
      double c[];
      if(ema <= 0 || CopyClose(_Symbol, PERIOD_H1, 1, 1, c) != 1) return(false);
      if(lado == 0 && c[0] < ema) return(false);
      if(lado == 1 && c[0] > ema) return(false);
   }
   if(InpFiltroVolatilidade > 0)
   {
      double med = MedianaATR();
      if(med <= 0 || atr > InpFiltroVolatilidade * med) return(false);
   }
   if(InpFiltroRSI)
   {
      double rsi = Buffer(hRSI, 1);
      if(rsi <= 0) return(false);
      if(lado == 0 && rsi > 80) return(false);
      if(lado == 1 && rsi < 20) return(false);
   }
   return(true);
}

bool AbrirOrdem(int lado, double lote, double sl)
{
   double maxV = MathMin(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), InpLoteMaxOrdem);
   if(lote < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN) || lote > maxV) return(false);
   sl = NormalizeDouble(sl, _Digits);
   bool ok = (lado == 0) ? trade.Buy(lote, _Symbol, 0.0, sl, 0.0, "GradeProtegida")
                         : trade.Sell(lote, _Symbol, 0.0, sl, 0.0, "GradeProtegida");
   if(!ok) Print("GradeProtegida: ordem recusada: ", trade.ResultRetcodeDescription());
   return(ok);
}

//+------------------------------------------------------------------+
void OnTick()
{
   // 1. Proteção de equity
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE);
   double patrimonio = AccountInfoDouble(ACCOUNT_EQUITY);
   if(InpProtecaoEquityPct > 0 && patrimonio < saldo * (1.0 - InpProtecaoEquityPct / 100.0))
   {
      Print("GradeProtegida: proteção de equity acionada. Fechando tudo.");
      FecharLado(-1);
      return;
   }

   // 2. Sexta-feira: fecha tudo
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta)
   {
      FecharLado(-1);
      return;
   }

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool spreadOk = (ask - bid) <= InpSpreadMaxPontos * _Point;
   double atr = Buffer(hATR, 1);

   for(int lado = 0; lado < 2; lado++)
   {
      double vol, medio, extremo, ultimoLote;
      int n = Cesta(lado, vol, medio, extremo, ultimoLote);

      // 3. Sem cesta aberta: começa uma nova
      if(n == 0)
      {
         if(!spreadOk || atr <= 0 || !PodeAbrirCesta(lado, atr)) continue;
         double passo = InpPassoATR * atr;
         double l0 = AjustarLote(LoteInicial(passo));
         if(l0 < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
         {
            if(TimeCurrent() - ultimoAvisoLote > 3600)
            {
               Print("GradeProtegida: saldo pequeno para o risco escolhido (lote calculado ",
                     DoubleToString(LoteInicial(passo), 4), "). Nenhuma cesta aberta.");
               ultimoAvisoLote = TimeCurrent();
            }
            continue;
         }
         double entrada = (lado == 0) ? ask : bid;
         passoCesta[lado] = passo;
         alvoDist[lado]   = InpAlvoATR * atr;
         lote0[lado]      = l0;
         stopCesta[lado]  = (lado == 0) ? entrada - InpNiveis * passo : entrada + InpNiveis * passo;
         if(AbrirOrdem(lado, l0, stopCesta[lado]))
         {
            SalvarCesta(lado);
            Cesta(lado, vol, medio, extremo, ultimoLote);
            AjustarSLTP(lado, medio);
         }
         continue;
      }

      if(passoCesta[lado] <= 0 && !LerCesta(lado)) continue;   // cesta sem dados: não mexe

      // 4. Preço andou contra: novo nível
      if(n < InpNiveis && spreadOk)
      {
         bool novoNivel = (lado == 0) ? (ask <= extremo - passoCesta[lado])
                                      : (bid >= extremo + passoCesta[lado]);
         if(novoNivel)
         {
            double lote = AjustarLote(lote0[lado] * MathPow(InpMultiplicador, n));
            if(AbrirOrdem(lado, lote, stopCesta[lado]))
               Cesta(lado, vol, medio, extremo, ultimoLote);
         }
      }

      // 5. Mesmo SL e TP em todas as ordens da cesta
      AjustarSLTP(lado, medio);
   }
}
//+------------------------------------------------------------------+
