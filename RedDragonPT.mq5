//+------------------------------------------------------------------+
//| RedDragonPT.mq5                                                  |
//| Reprodução em português da lógica de grade do RedDragon v1.03    |
//| (Logic 1), feita a partir dos parâmetros que o usuário usa.      |
//| NÃO é o código original: o código-fonte do RedDragon não está    |
//| disponível, então detalhes internos (Logic 2-5, arredondamento   |
//| de lote, leitura exata do filtro RSI, unidade do pip) foram      |
//| deduzidos e podem diferir. Confira no Testador de Estratégias    |
//| lado a lado com o RedDragon antes de confiar na cópia.           |
//|                                                                  |
//| Dois modos (input InpModo):                                      |
//|                                                                  |
//| MODO_ORIGINAL - igual aos parâmetros do RedDragon do usuário:    |
//|   XAUUSD M1, lote inicial 5,0, compra e venda ao mesmo tempo,    |
//|   nova ordem a cada 22 pips contra, lote x1,59 a cada nível,     |
//|   até 40 ordens por lado, alvo de 20 pips a partir do preço      |
//|   médio da cesta, filtro RSI(14) H2 20/80, sem stop, sem         |
//|   proteção de equity, para tudo em +50% do depósito, 0-24h.      |
//|   Teste (tools/pesquisa_grade.py): levou a conta ao stop-out em  |
//|   100% das janelas de 3 meses de 2011-2018 e de 2026.            |
//|                                                                  |
//| MODO_PROTEGIDO (padrão) - mesma lógica de cesta, com o risco     |
//|   limitado: 5 níveis, multiplicador 1,0, passo 3 ATR e alvo      |
//|   2 ATR de H1, stop da cesta inteira gravado como SL em cada     |
//|   ordem e calculado para custar 1% do saldo, proteção de equity  |
//|   de 5%, filtros de EMA 200 H1 e de volatilidade, fecha na       |
//|   sexta às 20h. Teste: 0% de quebra, mas perdeu em 7 de 8 anos   |
//|   (2011-2018, -16% no total) e ficou perto de zero em 2026.      |
//|   É "melhor" por não quebrar, não por ganhar mais.               |
//|                                                                  |
//| Nenhum dos dois modos tem vantagem comprovada. Não use com       |
//| dinheiro real. Ainda não foi compilado num MT5 real.             |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "1.00"
#property description "Grade estilo RedDragon: modo original (fiel aos parâmetros) ou protegido (risco limitado)."

#include <Trade\Trade.mqh>

enum EModo
{
   MODO_ORIGINAL  = 0,  // Original (igual ao RedDragon, sem proteção)
   MODO_PROTEGIDO = 1   // Protegido (risco limitado)
};

input EModo  InpModo              = MODO_PROTEGIDO; // Modo de operação

input group "Modo original (valores do RedDragon do usuário)"
input double InpLoteInicial       = 5.0;   // Lote inicial (Lots)
input double InpAlvoPips          = 20;    // Alvo da cesta em pips a partir do preço médio (TakeProfit)
input double InpPassoPips         = 22;    // Distância entre ordens em pips (Pipstep)
input double InpMultOriginal      = 1.59;  // Multiplicador do lote (LotExponent)
input int    InpNiveisOriginal    = 40;    // Máximo de ordens por lado (MaxTrades)
input double InpValorPip          = 0.10;  // Quanto vale 1 pip em preço (0,10 = 10 pontos no ouro com 2 casas)
input double InpPararLucroPct     = 50.0;  // Para de operar quando o lucro chegar a esta % do depósito (0 = nunca)

input group "Modo protegido"
input int    InpNiveis            = 5;     // Máximo de ordens por lado
input double InpMultiplicador     = 1.0;   // Multiplicador do lote (1,0 = sem martingale)
input double InpPassoATR          = 3.0;   // Distância entre ordens, em ATR(14) de H1
input double InpAlvoATR           = 2.0;   // Alvo da cesta a partir do preço médio, em ATR(14) de H1
input double InpRiscoCestaPct     = 1.0;   // % do saldo perdido se o stop da cesta for atingido
input double InpProtecaoEquityPct = 5.0;   // Fecha tudo se o patrimônio cair esta % abaixo do saldo (0 = desliga)
input bool   InpFiltroTendencia   = true;  // Compra só acima da EMA 200 de H1; venda só abaixo
input double InpFiltroVolatilidade= 2.0;   // Não abre se ATR > X vezes a mediana de 20 dias (0 = desliga)
input bool   InpFecharSexta       = true;  // Fecha tudo na sexta-feira
input int    InpHoraSexta         = 20;    // Hora do servidor para fechar na sexta (não abre depois das 18h)
input double InpLoteMaxOrdem      = 5.0;   // Lote máximo por ordem (trava de segurança)

input group "Comum aos dois modos"
input bool   InpCompras           = true;  // Abrir cestas de compra
input bool   InpVendas            = true;  // Abrir cestas de venda
input bool   InpFiltroRSI         = true;  // RSI(14) de H2: não compra acima do nível alto, não vende abaixo do baixo
input double InpRSIAlto           = 80;    // Nível alto do RSI
input double InpRSIBaixo          = 20;    // Nível baixo do RSI
input int    InpSpreadMaxPontos   = 80;    // Não abre ordens com spread acima disto (pontos; 0 = sem limite)
input ulong  InpMagic             = 20261218; // Número mágico das ordens

CTrade trade;
int    hATR = INVALID_HANDLE, hEMA = INVALID_HANDLE, hRSI = INVALID_HANDLE;
datetime ultimoAvisoLote = 0;
bool   protegido;
int    niveis;
double mult;
double deposito = 0.0;   // saldo de referência para a meta de lucro do modo original

// Dados de cada cesta (0 = compra, 1 = venda). Ficam também em variáveis
// globais do terminal para sobreviver a um reinício do MT5.
double passoCesta[2], stopCesta[2], alvoDist[2], lote0[2];

//+------------------------------------------------------------------+
string NomeGV(string campo)
{
   return("RDPT_" + (string)InpMagic + "_" + _Symbol + "_" + campo);
}

void SalvarCesta(int lado)
{
   string l = (string)lado + "_";
   GlobalVariableSet(NomeGV(l + "passo"), passoCesta[lado]);
   GlobalVariableSet(NomeGV(l + "stop"),  stopCesta[lado]);
   GlobalVariableSet(NomeGV(l + "alvo"),  alvoDist[lado]);
   GlobalVariableSet(NomeGV(l + "lote"),  lote0[lado]);
}

bool LerCesta(int lado)
{
   string l = (string)lado + "_";
   if(!GlobalVariableCheck(NomeGV(l + "passo"))) return(false);
   passoCesta[lado] = GlobalVariableGet(NomeGV(l + "passo"));
   stopCesta[lado]  = GlobalVariableGet(NomeGV(l + "stop"));
   alvoDist[lado]   = GlobalVariableGet(NomeGV(l + "alvo"));
   lote0[lado]      = GlobalVariableGet(NomeGV(l + "lote"));
   return(passoCesta[lado] > 0);
}

//+------------------------------------------------------------------+
int OnInit()
{
   protegido = (InpModo == MODO_PROTEGIDO);
   niveis = protegido ? InpNiveis : InpNiveisOriginal;
   mult   = protegido ? InpMultiplicador : InpMultOriginal;
   if(niveis < 1 || niveis > 100 || mult < 1.0 || mult > 3.0 || InpValorPip <= 0 ||
      (protegido && (InpPassoATR <= 0 || InpAlvoATR <= 0 || InpRiscoCestaPct <= 0 || InpRiscoCestaPct > 10)) ||
      (!protegido && (InpLoteInicial <= 0 || InpPassoPips <= 0 || InpAlvoPips <= 0)))
   {
      Print("RedDragonPT: parâmetros inválidos.");
      return(INIT_PARAMETERS_INCORRECT);
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Print("RedDragonPT: a conta precisa ser do tipo hedging (compra e venda ao mesmo tempo).");
      return(INIT_FAILED);
   }
   hATR = iATR(_Symbol, PERIOD_H1, 14);
   hEMA = iMA(_Symbol, PERIOD_H1, 200, 0, MODE_EMA, PRICE_CLOSE);
   hRSI = iRSI(_Symbol, PERIOD_H2, 14, PRICE_CLOSE);
   if(hATR == INVALID_HANDLE || hEMA == INVALID_HANDLE || hRSI == INVALID_HANDLE)
   {
      Print("RedDragonPT: não consegui criar os indicadores.");
      return(INIT_FAILED);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   for(int s = 0; s < 2; s++) LerCesta(s);

   // Depósito de referência: o saldo da primeira vez que o robô rodou nesta conta
   if(GlobalVariableCheck(NomeGV("deposito")))
      deposito = GlobalVariableGet(NomeGV("deposito"));
   else
   {
      deposito = AccountInfoDouble(ACCOUNT_BALANCE);
      GlobalVariableSet(NomeGV("deposito"), deposito);
   }
   if(!protegido)
      Print("RedDragonPT: MODO ORIGINAL, sem stop e com martingale. No teste levou a conta ao stop-out em todas as janelas.");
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

// Conta as ordens do lado e devolve volume total, preço médio, nível mais distante e o lote dele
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
         Print("RedDragonPT: falha ao fechar ", tk, ": ", trade.ResultRetcodeDescription());
   }
}

// Mesmo TP (médio ± alvo) em todas as ordens do lado; no modo protegido, também o mesmo SL
void AjustarSLTP(int lado, double medio)
{
   double tp = NormalizeDouble(lado == 0 ? medio + alvoDist[lado] : medio - alvoDist[lado], _Digits);
   double sl = protegido ? NormalizeDouble(stopCesta[lado], _Digits) : 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk) || LadoDaPosicao() != lado) continue;
      double slAtual = PositionGetDouble(POSITION_SL);
      double tpAtual = PositionGetDouble(POSITION_TP);
      if(MathAbs(slAtual - sl) < _Point && MathAbs(tpAtual - tp) < _Point) continue;
      if(!trade.PositionModify(tk, sl, tp))
         Print("RedDragonPT: falha ao ajustar SL/TP de ", tk, ": ", trade.ResultRetcodeDescription());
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

// Modo protegido: lote do primeiro nível para o stop da cesta custar InpRiscoCestaPct do saldo
double LoteInicialRisco(double passo)
{
   double tickValor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickTam   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickValor <= 0 || tickTam <= 0 || passo <= 0) return(0.0);
   double valorPorUnidade = tickValor / tickTam;   // dinheiro por 1,0 de preço com 1 lote
   double soma = 0.0;
   for(int k = 0; k < niveis; k++) soma += MathPow(mult, k) * (niveis - k);
   double risco = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiscoCestaPct / 100.0;
   return(risco / (valorPorUnidade * soma * passo));
}

bool PodeAbrirCesta(int lado, double atr)
{
   if(lado == 0 && !InpCompras) return(false);
   if(lado == 1 && !InpVendas)  return(false);
   if(InpFiltroRSI)
   {
      double rsi = Buffer(hRSI, 1);
      if(rsi <= 0) return(false);
      if(lado == 0 && rsi > InpRSIAlto)  return(false);
      if(lado == 1 && rsi < InpRSIBaixo) return(false);
   }
   if(!protegido) return(true);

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
   return(true);
}

bool AbrirOrdem(int lado, double lote, double sl)
{
   double maxV = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(protegido) maxV = MathMin(maxV, InpLoteMaxOrdem);
   if(lote > maxV)
   {
      if(protegido) return(false);
      lote = AjustarLote(maxV);   // modo original: limitado ao máximo da corretora
   }
   if(lote < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)) return(false);
   sl = protegido ? NormalizeDouble(sl, _Digits) : 0.0;
   bool ok = (lado == 0) ? trade.Buy(lote, _Symbol, 0.0, sl, 0.0, "RedDragonPT")
                         : trade.Sell(lote, _Symbol, 0.0, sl, 0.0, "RedDragonPT");
   if(!ok) Print("RedDragonPT: ordem recusada: ", trade.ResultRetcodeDescription());
   return(ok);
}

//+------------------------------------------------------------------+
void OnTick()
{
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE);
   double patrimonio = AccountInfoDouble(ACCOUNT_EQUITY);

   if(protegido)
   {
      // Proteção de equity
      if(InpProtecaoEquityPct > 0 && patrimonio < saldo * (1.0 - InpProtecaoEquityPct / 100.0))
      {
         Print("RedDragonPT: proteção de equity acionada. Fechando tudo.");
         FecharLado(-1);
         return;
      }
      // Sexta-feira: fecha tudo
      MqlDateTime t;
      TimeToStruct(TimeCurrent(), t);
      if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta)
      {
         FecharLado(-1);
         return;
      }
   }
   else if(InpPararLucroPct > 0 && deposito > 0 && patrimonio >= deposito * (1.0 + InpPararLucroPct / 100.0))
   {
      // Modo original: meta de lucro sobre o depósito atingida, fecha e para
      FecharLado(-1);
      return;
   }

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool spreadOk = (InpSpreadMaxPontos <= 0) || ((ask - bid) <= InpSpreadMaxPontos * _Point);
   double atr = Buffer(hATR, 1);

   for(int lado = 0; lado < 2; lado++)
   {
      double vol, medio, extremo, ultimoLote;
      int n = Cesta(lado, vol, medio, extremo, ultimoLote);

      // Sem cesta aberta: começa uma nova
      if(n == 0)
      {
         if(!spreadOk || !PodeAbrirCesta(lado, atr)) continue;
         double passo, alvo, l0;
         if(protegido)
         {
            if(atr <= 0) continue;
            passo = InpPassoATR * atr;
            alvo  = InpAlvoATR * atr;
            l0    = AjustarLote(LoteInicialRisco(passo));
            if(l0 < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
            {
               if(TimeCurrent() - ultimoAvisoLote > 3600)
               {
                  Print("RedDragonPT: saldo pequeno para o risco escolhido (lote calculado ",
                        DoubleToString(LoteInicialRisco(passo), 4), "). Nenhuma cesta aberta.");
                  ultimoAvisoLote = TimeCurrent();
               }
               continue;
            }
         }
         else
         {
            passo = InpPassoPips * InpValorPip;
            alvo  = InpAlvoPips * InpValorPip;
            l0    = AjustarLote(InpLoteInicial);
         }
         double entrada = (lado == 0) ? ask : bid;
         passoCesta[lado] = passo;
         alvoDist[lado]   = alvo;
         lote0[lado]      = l0;
         stopCesta[lado]  = (lado == 0) ? entrada - niveis * passo : entrada + niveis * passo;
         if(AbrirOrdem(lado, l0, stopCesta[lado]))
         {
            SalvarCesta(lado);
            Cesta(lado, vol, medio, extremo, ultimoLote);
            AjustarSLTP(lado, medio);
         }
         continue;
      }

      if(passoCesta[lado] <= 0 && !LerCesta(lado)) continue;   // cesta sem dados: não mexe

      // Preço andou contra: novo nível com lote multiplicado
      if(n < niveis && spreadOk)
      {
         bool novoNivel = (lado == 0) ? (ask <= extremo - passoCesta[lado])
                                      : (bid >= extremo + passoCesta[lado]);
         if(novoNivel)
         {
            double lote = AjustarLote(lote0[lado] * MathPow(mult, n));
            if(AbrirOrdem(lado, lote, stopCesta[lado]))
               Cesta(lado, vol, medio, extremo, ultimoLote);
         }
      }

      AjustarSLTP(lado, medio);
   }
}
//+------------------------------------------------------------------+
