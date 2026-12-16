//+------------------------------------------------------------------+
//| RedDragonPT.mq5  (v1.13)                                         |
//| Reprodução em português da lógica de grade do RedDragon v1.03    |
//| (Logic 1), feita a partir dos parâmetros que o usuário usa.      |
//| NÃO é o código original: o RedDragon só existe compilado (.ex5), |
//| então detalhes internos (Logic 2-5, arredondamento de lote,      |
//| leitura exata do filtro RSI, unidade do pip) foram deduzidos e   |
//| podem diferir. Compare os dois no Testador de Estratégias.       |
//|                                                                  |
//| MODOS (input InpModo)                                            |
//| ORIGINAL - parâmetros do .set do RedDragon: lote 0,1, nova       |
//|   ordem a cada 22 pips contra, lote x1,59 por nível, até 40      |
//|   ordens por lado, alvo de 20 pips sobre o preço médio, RSI H2   |
//|   20/80, sem stop, para em +50% do depósito. No teste           |
//|   (tools/pesquisa_grade.py) foi ao stop-out em 100% das janelas. |
//| PROTEGIDO (padrão) - mesma lógica de cesta com risco limitado:   |
//|   5 níveis, multiplicador 1,0, passo 3 ATR e alvo 2 ATR de H1,   |
//|   stop da cesta como SL em cada ordem custando 1% do saldo,      |
//|   proteção de equity 5%, filtros EMA 200 H1 e volatilidade,      |
//|   fecha na sexta. No teste não quebrou, mas perdeu em 7 de 8     |
//|   anos (2011-2018) e ficou perto de zero em 2026.                |
//|                                                                  |
//| ADMINISTRAÇÃO (v1.10, valem nos dois modos)                      |
//|  - Painel no gráfico com as duas cestas, resultado do dia,       |
//|    queda atual, nível de margem e próxima notícia.               |
//|  - Botões: Pausar/Retomar, Fechar compras, Fechar vendas,        |
//|    Fechar tudo. Fechar um lado também pausa esse lado até        |
//|    "Retomar". Os botões não funcionam no Testador (limitação do  |
//|    MT5), só em conta demo ou real.                               |
//|  - Travas: nível de margem mínimo depois da ordem, lote total    |
//|    máximo, perda diária máxima (fecha tudo e pausa até o dia     |
//|    seguinte), pausa perto de notícias de alto impacto do USD     |
//|    (calendário do MT5; não existe no Testador), novas tentativas |
//|    quando a corretora recusa por preço.                          |
//|  - Registro de cada ação em                                      |
//|    Arquivos comuns\MesaTrading\RedDragonPT_<conta>.csv           |
//|                                                                  |
//| Nenhum modo tem vantagem comprovada. Não use com dinheiro real.  |
//| Compilado no MetaEditor com 0 erros (16/12/2026). v1.12: pip  |
//| = 1 ponto (US$0,01), confirmado no histórico real do RedDragon: |
//| alvo US$0,20 do preço médio, passo US$0,22, lote x1,59.         |
//| v1.13: janela de horário para cestas novas, stop da cesta e      |
//| proteção de equity opcionais no modo original, NextBarOpen nos   |
//| dois modos, preset Candidato113 (melhor de 100 cenários).        |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "1.13"
#property description "Grade estilo RedDragon em português: modo original ou protegido, com painel, botões e travas."

#include <Trade\Trade.mqh>

enum EModo
{
   MODO_ORIGINAL  = 0,  // Original (igual ao RedDragon, sem proteção)
   MODO_PROTEGIDO = 1   // Protegido (risco limitado)
};

input EModo  InpModo              = MODO_PROTEGIDO; // Modo de operação

input group "Modo original (valores do RedDragon do usuário)"
input double InpLoteInicial       = 0.1;   // Lote inicial (FixedLot1)
input double InpAlvoPips          = 20;    // Alvo da cesta em pips a partir do preço médio (TakeProfit)
input double InpPassoPips         = 22;    // Distância entre ordens em pips (Pipstep)
input double InpMultOriginal      = 1.59;  // Multiplicador do lote (LotExponent)
input int    InpNiveisOriginal    = 40;    // Máximo de ordens por lado (MaxTrades)
input double InpValorPip          = 0.01;  // Quanto vale 1 pip em preço (0,01 = 1 ponto; confirmado no histórico real do RedDragon)
input double InpPararLucroPct     = 50.0;  // Para de operar quando o lucro chegar a esta % do depósito (StopIfProfitPercent; 0 = nunca)
input bool   InpNovaBarra         = true;  // Só abre ordens no primeiro tick de cada vela do gráfico (NextBarOpen; desde a 1.13 vale nos dois modos)
input int    InpDesvioPontos      = 10;    // Desvio de preço aceito na execução, em pontos (slip)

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
input ENUM_TIMEFRAMES InpRSITempo = PERIOD_H2; // Tempo gráfico do RSI (TimeFrameRsi = 16386 = H2)
input int    InpRSIPeriodo        = 14;    // Períodos do RSI (não aparece no .set do RedDragon; 14 é suposição)
input double InpRSIAlto           = 80;    // Nível alto do RSI
input double InpRSIBaixo          = 20;    // Nível baixo do RSI
input int    InpSpreadMaxPontos   = 80;    // Não abre ordens com spread acima disto (pontos; 0 = sem limite)
input ulong  InpMagic             = 20261218; // Número mágico das ordens

input group "Travas de segurança (0 = desliga)"
input double InpNivelMargemMin    = 300;   // Não abre ordem se o nível de margem ficar abaixo disto (%)
input double InpLoteTotalMax      = 0;     // Soma máxima de lotes abertos pelo robô (0 = sem limite)
input double InpPerdaDiariaPct    = 0;     // Perda do dia (% do saldo do início do dia) que fecha tudo e pausa até amanhã
input int    InpNoticiaMinAntes   = 0;     // Não abre ordens X minutos antes de notícia de alto impacto do USD
input int    InpNoticiaMinDepois  = 0;     // ... nem X minutos depois
input int    InpTentativas        = 3;     // Tentativas quando a corretora recusa a ordem por preço

input group "Horário e travas extras (1.13)"
input int    InpHoraInicio        = 0;     // Hora do servidor a partir da qual abre cestas novas
input int    InpHoraFim           = 24;    // Hora do servidor em que para de abrir cestas novas (as abertas seguem)
input double InpStopCestaOrigPct  = 0;     // Modo original: fecha a cesta se a perda dela passar desta % do saldo (0 = desliga)
input double InpEquityOrigPct     = 0;     // Modo original: fecha tudo se o patrimônio cair esta % abaixo do saldo (0 = desliga)

input group "Painel e registro"
input bool   InpPainel            = true;  // Mostrar painel e botões no gráfico
input int    InpPainelX           = 10;    // Posição do painel: distância da esquerda (pixels)
input int    InpPainelY           = 25;    // Posição do painel: distância do topo (pixels)
input bool   InpRegistroCSV       = true;  // Gravar cada ação em arquivo CSV

CTrade trade;
int    hATR = INVALID_HANDLE, hEMA = INVALID_HANDLE, hRSI = INVALID_HANDLE;
datetime ultimoAvisoLote = 0;
bool   protegido;
int    niveis;
double mult;
double deposito = 0.0;          // saldo de referência para a meta de lucro do modo original

// Pausas (gravadas em variáveis globais do terminal)
bool     pausaManual = false;   // botão Pausar
bool     pausaLado[2];          // lado fechado pelo botão
datetime pausaDiaAte = 0;       // perda diária: pausado até este horário
bool     metaAtingida = false;  // modo original: +X% do depósito

// Notícias (cache)
datetime proxNoticia = 0;
string   proxNoticiaNome = "";
datetime ultimaBuscaNoticia = 0;

// Dados de cada cesta (0 = compra, 1 = venda)
double passoCesta[2], stopCesta[2], alvoDist[2], lote0[2];

#define PFX "RDPT_"

//+------------------------------------------------------------------+
//| Variáveis globais do terminal (sobrevivem a reinício do MT5)     |
//+------------------------------------------------------------------+
string NomeGV(string campo)
{
   return(PFX + (string)InpMagic + "_" + _Symbol + "_" + campo);
}

void GVSet(string campo, double v) { GlobalVariableSet(NomeGV(campo), v); }
double GVGet(string campo, double padrao)
{
   if(!GlobalVariableCheck(NomeGV(campo))) return(padrao);
   return(GlobalVariableGet(NomeGV(campo)));
}

void SalvarCesta(int lado)
{
   string l = (string)lado + "_";
   GVSet(l + "passo", passoCesta[lado]);
   GVSet(l + "stop",  stopCesta[lado]);
   GVSet(l + "alvo",  alvoDist[lado]);
   GVSet(l + "lote",  lote0[lado]);
}

bool LerCesta(int lado)
{
   string l = (string)lado + "_";
   passoCesta[lado] = GVGet(l + "passo", 0.0);
   stopCesta[lado]  = GVGet(l + "stop",  0.0);
   alvoDist[lado]   = GVGet(l + "alvo",  0.0);
   lote0[lado]      = GVGet(l + "lote",  0.0);
   return(passoCesta[lado] > 0);
}

void SalvarPausas()
{
   GVSet("pausaManual", pausaManual ? 1 : 0);
   GVSet("pausaCompra", pausaLado[0] ? 1 : 0);
   GVSet("pausaVenda",  pausaLado[1] ? 1 : 0);
   GVSet("pausaDiaAte", (double)pausaDiaAte);
   GVSet("meta",        metaAtingida ? 1 : 0);
}

void LerPausas()
{
   pausaManual  = GVGet("pausaManual", 0) > 0;
   pausaLado[0] = GVGet("pausaCompra", 0) > 0;
   pausaLado[1] = GVGet("pausaVenda",  0) > 0;
   pausaDiaAte  = (datetime)(long)GVGet("pausaDiaAte", 0);
   metaAtingida = GVGet("meta", 0) > 0;
}

//+------------------------------------------------------------------+
//| Registro em CSV                                                  |
//+------------------------------------------------------------------+
void Registrar(string evento, int lado, double lote, double preco, string detalhe)
{
   string ladoTxt = (lado == 0) ? "compra" : (lado == 1 ? "venda" : "-");
   PrintFormat("RedDragonPT: %s %s %.2f @ %s %s", evento, ladoTxt, lote, DoubleToString(preco, _Digits), detalhe);
   if(!InpRegistroCSV) return;
   string nome = "MesaTrading\\RedDragonPT_" + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ".csv";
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
   protegido = (InpModo == MODO_PROTEGIDO);
   niveis = protegido ? InpNiveis : InpNiveisOriginal;
   mult   = protegido ? InpMultiplicador : InpMultOriginal;
   if(niveis < 1 || niveis > 100 || mult < 1.0 || mult > 3.0 || InpValorPip <= 0 ||
      InpTentativas < 1 || InpTentativas > 10 ||
      InpHoraInicio < 0 || InpHoraFim > 24 || InpHoraInicio >= InpHoraFim ||
      InpStopCestaOrigPct < 0 || InpEquityOrigPct < 0 ||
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
   hRSI = iRSI(_Symbol, InpRSITempo, InpRSIPeriodo, PRICE_CLOSE);
   if(hATR == INVALID_HANDLE || hEMA == INVALID_HANDLE || hRSI == INVALID_HANDLE)
   {
      Print("RedDragonPT: não consegui criar os indicadores.");
      return(INIT_FAILED);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpDesvioPontos);
   for(int s = 0; s < 2; s++) LerCesta(s);
   LerPausas();

   // Depósito de referência: o saldo da primeira vez que o robô rodou nesta conta
   deposito = GVGet("deposito", 0.0);
   if(deposito <= 0)
   {
      deposito = AccountInfoDouble(ACCOUNT_BALANCE);
      GVSet("deposito", deposito);
   }
   Registrar("inicio", -1, 0, 0, protegido ? "modo protegido" : "MODO ORIGINAL sem stop e com martingale");
   if(InpPainel) CriarPainel();
   EventSetTimer(1);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   if(hEMA != INVALID_HANDLE) IndicatorRelease(hEMA);
   if(hRSI != INVALID_HANDLE) IndicatorRelease(hRSI);
   ObjectsDeleteAll(0, PFX);
   ChartRedraw();
}

//+------------------------------------------------------------------+
//| Posições                                                         |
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

// Conta as ordens do lado e devolve volume total, preço médio, nível mais distante,
// lote dele e o resultado flutuante (lucro + swap)
int Cesta(int lado, double &volume, double &medio, double &extremo, double &ultimoLote, double &flutuante)
{
   int n = 0;
   double somaPV = 0.0;
   volume = 0.0; medio = 0.0; extremo = 0.0; ultimoLote = 0.0; flutuante = 0.0;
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
      flutuante += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      n++;
   }
   if(volume > 0) medio = somaPV / volume;
   return(n);
}

double LotesAbertos()
{
   double v, m, e, u, f, total = 0.0;
   for(int s = 0; s < 2; s++) { Cesta(s, v, m, e, u, f); total += v; }
   return(total);
}

bool RecusaPorPreco(uint rc)
{
   return(rc == TRADE_RETCODE_REQUOTE || rc == TRADE_RETCODE_PRICE_CHANGED ||
          rc == TRADE_RETCODE_PRICE_OFF || rc == TRADE_RETCODE_TIMEOUT ||
          rc == TRADE_RETCODE_CONNECTION);
}

void FecharLado(int lado, string motivo)   // lado = -1 fecha os dois
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || !MinhaPosicao(tk)) continue;
      int l = LadoDaPosicao();
      if(lado >= 0 && l != lado) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      bool ok = false;
      for(int t = 0; t < InpTentativas && !ok; t++)
      {
         ok = trade.PositionClose(tk);
         if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
         if(!ok) Sleep(300);
      }
      if(ok) Registrar("fechou", l, vol, trade.ResultPrice(), motivo);
      else   Registrar("falha_fechar", l, vol, 0, motivo + ": " + trade.ResultRetcodeDescription());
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
         Registrar("falha_sltp", lado, 0, tp, trade.ResultRetcodeDescription());
   }
}

//+------------------------------------------------------------------+
//| Indicadores e cálculos                                           |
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

datetime InicioDoDia(datetime t) { return(t - (t % 86400)); }

// Resultado do dia: fechado (negócios de hoje) + flutuante das posições do robô
double ResultadoDia(double &saldoInicioDia)
{
   double fechado = 0.0;
   datetime ini = InicioDoDia(TimeCurrent());
   if(HistorySelect(ini, TimeCurrent() + 60))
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
   double v, m, e, u, f, flut = 0.0;
   for(int s = 0; s < 2; s++) { Cesta(s, v, m, e, u, f); flut += f; }
   saldoInicioDia = AccountInfoDouble(ACCOUNT_BALANCE) - fechado;
   return(fechado + flut);
}

//+------------------------------------------------------------------+
//| Notícias de alto impacto do USD (calendário do MT5)              |
//+------------------------------------------------------------------+
void AtualizarNoticias()
{
   if(InpNoticiaMinAntes <= 0 && InpNoticiaMinDepois <= 0) return;
   if(MQLInfoInteger(MQL_TESTER)) return;               // o calendário não existe no Testador
   if(TimeCurrent() - ultimaBuscaNoticia < 300) return;  // busca a cada 5 minutos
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

//+------------------------------------------------------------------+
//| Filtros e envio de ordens                                        |
//+------------------------------------------------------------------+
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
   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   if(t.hour < InpHoraInicio || t.hour >= InpHoraFim) return(false);
   if(!protegido) return(true);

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

// Confere margem e lote total antes de enviar
bool MargemOk(int lado, double lote, string &motivo)
{
   if(InpLoteTotalMax > 0 && LotesAbertos() + lote > InpLoteTotalMax + 1e-9)
   {
      motivo = "lote total acima do limite";
      return(false);
   }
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

bool AbrirOrdem(int lado, double lote, double sl, string evento)
{
   double maxV = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(protegido) maxV = MathMin(maxV, InpLoteMaxOrdem);
   if(lote > maxV)
   {
      if(protegido) return(false);
      lote = AjustarLote(maxV);   // modo original: limitado ao máximo da corretora
   }
   if(lote < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)) return(false);
   string motivo = "";
   if(!MargemOk(lado, lote, motivo))
   {
      static datetime ultimoAviso = 0;
      if(TimeCurrent() - ultimoAviso > 600)
      {
         Registrar("bloqueada", lado, lote, 0, motivo);
         ultimoAviso = TimeCurrent();
      }
      return(false);
   }
   sl = protegido ? NormalizeDouble(sl, _Digits) : 0.0;
   bool ok = false;
   for(int t = 0; t < InpTentativas && !ok; t++)
   {
      ok = (lado == 0) ? trade.Buy(lote, _Symbol, 0.0, sl, 0.0, "RedDragonPT")
                       : trade.Sell(lote, _Symbol, 0.0, sl, 0.0, "RedDragonPT");
      if(!ok && !RecusaPorPreco(trade.ResultRetcode())) break;
      if(!ok) Sleep(300);
   }
   if(ok) Registrar(evento, lado, lote, trade.ResultPrice(), "");
   else   Registrar("recusada", lado, lote, 0, trade.ResultRetcodeDescription());
   return(ok);
}

//+------------------------------------------------------------------+
//| Estado geral: por que não está abrindo ordens                    |
//+------------------------------------------------------------------+
string MotivoPausa()
{
   if(metaAtingida) return("meta de lucro atingida");
   if(pausaManual) return("pausado no botão");
   if(pausaDiaAte > TimeCurrent()) return("perda diária atingida");
   if(PertoDeNoticia()) return("perto de notícia");
   return("");
}

//+------------------------------------------------------------------+
void OnTick()
{
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE);
   double patrimonio = AccountInfoDouble(ACCOUNT_EQUITY);
   AtualizarNoticias();

   if(protegido)
   {
      if(InpProtecaoEquityPct > 0 && patrimonio < saldo * (1.0 - InpProtecaoEquityPct / 100.0) && LotesAbertos() > 0)
      {
         FecharLado(-1, "proteção de equity");
         return;
      }
      MqlDateTime t;
      TimeToStruct(TimeCurrent(), t);
      if(InpFecharSexta && t.day_of_week == 5 && t.hour >= InpHoraSexta)
      {
         if(LotesAbertos() > 0) FecharLado(-1, "fechamento de sexta");
         return;
      }
   }
   else
   {
      // Travas opcionais do modo original (desligadas = igual ao RedDragon)
      if(InpEquityOrigPct > 0 && patrimonio < saldo * (1.0 - InpEquityOrigPct / 100.0) && LotesAbertos() > 0)
      {
         FecharLado(-1, "proteção de equity (original)");
         return;
      }
      if(InpStopCestaOrigPct > 0)
      {
         for(int s = 0; s < 2; s++)
         {
            double v, m, e, u, f;
            if(Cesta(s, v, m, e, u, f) > 0 && f <= -saldo * InpStopCestaOrigPct / 100.0)
               FecharLado(s, "stop da cesta (original)");
         }
      }
      if(!metaAtingida && InpPararLucroPct > 0 && deposito > 0 &&
         patrimonio >= deposito * (1.0 + InpPararLucroPct / 100.0))
      {
         FecharLado(-1, "meta de lucro sobre o depósito");
         metaAtingida = true;
         SalvarPausas();
         return;
      }
   }

   // Perda diária
   if(InpPerdaDiariaPct > 0 && pausaDiaAte <= TimeCurrent())
   {
      double saldoIni;
      double res = ResultadoDia(saldoIni);
      if(saldoIni > 0 && res <= -saldoIni * InpPerdaDiariaPct / 100.0)
      {
         FecharLado(-1, "perda diária");
         pausaDiaAte = InicioDoDia(TimeCurrent()) + 86400;
         SalvarPausas();
         return;
      }
   }

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool spreadOk = (InpSpreadMaxPontos <= 0) || ((ask - bid) <= InpSpreadMaxPontos * _Point);
   double atr = Buffer(hATR, 1);
   bool bloqueado = (MotivoPausa() != "");

   // NextBarOpen: só abre ordens no primeiro tick de cada vela do gráfico
   static datetime ultimaVela = 0;
   datetime velaAtual = iTime(_Symbol, _Period, 0);
   bool velaNova = (velaAtual != ultimaVela);
   ultimaVela = velaAtual;
   if(InpNovaBarra && !velaNova) bloqueado = true;

   for(int lado = 0; lado < 2; lado++)
   {
      double vol, medio, extremo, ultimoLote, flut;
      int n = Cesta(lado, vol, medio, extremo, ultimoLote, flut);
      bool ladoLivre = !bloqueado && !pausaLado[lado];

      // Sem cesta aberta: começa uma nova
      if(n == 0)
      {
         if(!ladoLivre || !spreadOk || !PodeAbrirCesta(lado, atr)) continue;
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
                  Registrar("sem_lote", lado, LoteInicialRisco(passo), 0,
                            "saldo pequeno para o risco escolhido; nenhuma cesta aberta");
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
         if(AbrirOrdem(lado, l0, stopCesta[lado], "nova_cesta"))
         {
            SalvarCesta(lado);
            Cesta(lado, vol, medio, extremo, ultimoLote, flut);
            AjustarSLTP(lado, medio);
         }
         continue;
      }

      if(passoCesta[lado] <= 0 && !LerCesta(lado)) continue;   // cesta sem dados: não mexe

      // Preço andou contra: novo nível com lote multiplicado
      if(ladoLivre && n < niveis && spreadOk)
      {
         bool novoNivel = (lado == 0) ? (ask <= extremo - passoCesta[lado])
                                      : (bid >= extremo + passoCesta[lado]);
         if(novoNivel)
         {
            double lote = AjustarLote(lote0[lado] * MathPow(mult, n));
            if(AbrirOrdem(lado, lote, stopCesta[lado], "nivel_" + (string)(n + 1)))
               Cesta(lado, vol, medio, extremo, ultimoLote, flut);
         }
      }

      AjustarSLTP(lado, medio);
   }
   if(InpPainel) AtualizarPainel();
}

// Registra fechamentos feitos pelo servidor (alvo ou stop)
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;
   long motivo = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   if(motivo != DEAL_REASON_TP && motivo != DEAL_REASON_SL && motivo != DEAL_REASON_SO) return;
   // negócio de saída de uma compra é uma venda, e vice-versa
   int lado = (HistoryDealGetInteger(trans.deal, DEAL_TYPE) == DEAL_TYPE_SELL) ? 0 : 1;
   string txt = (motivo == DEAL_REASON_TP) ? "alvo" : (motivo == DEAL_REASON_SL ? "stop da cesta" : "STOP-OUT da corretora");
   Registrar("fechou", lado, HistoryDealGetDouble(trans.deal, DEAL_VOLUME),
             HistoryDealGetDouble(trans.deal, DEAL_PRICE),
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
      ObjectSetInteger(0, fundo, OBJPROP_BGCOLOR, C'25,28,36');
      ObjectSetInteger(0, fundo, OBJPROP_BORDER_TYPE, BORDER_FLAT);
      ObjectSetInteger(0, fundo, OBJPROP_COLOR, C'70,75,90');
      ObjectSetInteger(0, fundo, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, fundo, OBJPROP_HIDDEN, true);
   }
   AtualizarPainel();
}

string LinhaCesta(int lado)
{
   double vol, medio, extremo, ultimoLote, flut;
   int n = Cesta(lado, vol, medio, extremo, ultimoLote, flut);
   string nome = (lado == 0) ? "Compras" : "Vendas ";
   if(n == 0) return(nome + ": sem cesta" + (pausaLado[lado] ? " (lado pausado)" : ""));
   double alvo = (lado == 0) ? medio + alvoDist[lado] : medio - alvoDist[lado];
   string txt = StringFormat("%s: %d/%d ordens  %.2f lotes  médio %s  alvo %s",
                             nome, n, niveis, vol, DoubleToString(medio, _Digits), DoubleToString(alvo, _Digits));
   if(protegido) txt += "  stop " + DoubleToString(stopCesta[lado], _Digits);
   txt += StringFormat("  %+.2f", flut);
   return(txt);
}

void AtualizarPainel()
{
   if(!InpPainel) return;
   // No Testador sem visualização o painel só deixaria o teste lento
   if(MQLInfoInteger(MQL_TESTER) && !MQLInfoInteger(MQL_VISUAL_MODE)) return;
   static uint ultimo = 0;
   if(GetTickCount() - ultimo < 500) return;
   ultimo = GetTickCount();
   int x = InpPainelX + 8, y = InpPainelY + 6;
   string moeda = AccountInfoString(ACCOUNT_CURRENCY);
   string motivo = MotivoPausa();
   string estado = (motivo == "") ? "OPERANDO" : "PAUSADO (" + motivo + ")";
   Rotulo(PFX + "l0", x, y, "RedDragonPT 1.13  |  Modo: " + (protegido ? "Protegido" : ((InpStopCestaOrigPct > 0 || InpEquityOrigPct > 0) ? "ORIGINAL com travas" : "ORIGINAL (sem stop)")) +
          "  |  " + estado, motivo == "" ? clrLimeGreen : clrOrange);
   Rotulo(PFX + "l1", x, y + 16, LinhaCesta(0), clrWhite);
   Rotulo(PFX + "l2", x, y + 32, LinhaCesta(1), clrWhite);

   double saldoIni;
   double resDia = ResultadoDia(saldoIni);
   double saldo = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double queda = (saldo > 0) ? MathMax(0.0, (saldo - eq) / saldo * 100.0) : 0.0;
   double margem = AccountInfoDouble(ACCOUNT_MARGIN);
   string nivel = (margem > 0) ? DoubleToString(eq / margem * 100.0, 0) + "%" : "-";
   Rotulo(PFX + "l3", x, y + 48, StringFormat("Hoje: %+.2f %s  |  Queda atual: %.1f%%  |  Nível de margem: %s",
                                              resDia, moeda, queda, nivel),
          resDia >= 0 ? clrWhite : clrTomato);
   Rotulo(PFX + "l4", x, y + 64, StringFormat("Saldo %.2f  Patrimônio %.2f  Spread %d pts",
                                              saldo, eq, (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD)), clrSilver);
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
   bool pausado = pausaManual || pausaLado[0] || pausaLado[1] || pausaDiaAte > TimeCurrent() || metaAtingida;
   Botao(PFX + "bPausa",  x,       by, 105, pausado ? "Retomar" : "Pausar", pausado ? C'0,120,60' : C'150,110,0');
   Botao(PFX + "bCompra", x + 113, by, 110, "Fechar compras", C'40,70,140');
   Botao(PFX + "bVenda",  x + 231, by, 110, "Fechar vendas",  C'40,70,140');
   Botao(PFX + "bTudo",   x + 349, by, 105, "Fechar tudo",    C'170,40,40');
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
      bool pausado = pausaManual || pausaLado[0] || pausaLado[1] || pausaDiaAte > TimeCurrent();
      if(pausado)
      {
         pausaManual = false; pausaLado[0] = false; pausaLado[1] = false; pausaDiaAte = 0;
         Registrar("retomou", -1, 0, 0, "botão");
      }
      else if(metaAtingida)
      {
         // modo original: recomeça contando a meta a partir do saldo de agora
         metaAtingida = false;
         deposito = AccountInfoDouble(ACCOUNT_BALANCE);
         GVSet("deposito", deposito);
         Registrar("retomou", -1, 0, 0, "botão; nova meta a partir do saldo atual");
      }
      else
      {
         pausaManual = true;
         Registrar("pausou", -1, 0, 0, "botão: não abre novas ordens; as abertas seguem com alvo e stop");
      }
   }
   else if(sparam == PFX + "bCompra") { pausaLado[0] = true; FecharLado(0, "botão Fechar compras"); }
   else if(sparam == PFX + "bVenda")  { pausaLado[1] = true; FecharLado(1, "botão Fechar vendas"); }
   else if(sparam == PFX + "bTudo")
   {
      pausaManual = true;
      FecharLado(-1, "botão Fechar tudo");
   }
   SalvarPausas();
   AtualizarPainel();
}
//+------------------------------------------------------------------+
