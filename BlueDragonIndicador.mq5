//+------------------------------------------------------------------+
//| BlueDragonIndicador.mq5  (v1.05, 21/12/2026)                     |
//| 1.05: altura das linhas medida (no Mac as linhas se encavalavam)|
//|       e quadro no canto de baixo, longe do painel do robô.       |
//| 1.04: quadro mais largo (o texto saía cortado no Mac); aviso de |
//|       tempo errado em linha própria e em vermelho.               |
//| 1.03: FVG em cores claras (verde-claro e rosa) e só os abertos por |
//|       padrão (os preenchidos pesavam no gráfico).                |
//| 1.02: áreas de FVG (vazio de 3 velas): abertas coloridas, as já |
//|       preenchidas em cinza; FVG aberto mais perto no quadro.     |
//| 1.01: o texto vai num quadro com fundo (antes ficava por cima    |
//|       das velas); canto, letra e cores nos parâmetros.           |
//| Indicador do método Blue Dragon para puxar no gráfico (só mostra,|
//| não opera). Use no XAUUSD H4, o tempo do robô.                   |
//|                                                                  |
//| O que desenha:                                                   |
//|  - Canal: máxima e mínima das 20 velas ANTERIORES (azul).        |
//|  - EMA200 (laranja): usada pela mão da 1.12.                     |
//|  - Seta verde/vermelha na vela de ENTRADA (a seguinte à vela que |
//|    fechou fora do canal), no preço de abertura.                  |
//|  - Texto no canto: último sinal com stop 2 ATR, alvo 3x, zero a  |
//|    zero (1x o risco), trava de lucro (1,25x -> +0,5x), força da  |
//|    tendência em ATR e a mão que a 1.12 usaria (faixas B).        |
//|                                                                  |
//| As setas são o sinal puro. O robô pode não abrir num sinal: já   |
//| tem 2 posições, a aberta é do outro lado ou ainda corre risco.   |
//+------------------------------------------------------------------+
#property copyright   "Mesa de pesquisa de trading"
#property version     "1.05"
#property description "Blue Dragon Indicador 1.05: canal de 20 velas, EMA200, setas de entrada, stop/alvo, mão da 1.12 e áreas de FVG. Só mostra, não opera."
#property indicator_chart_window
#property indicator_buffers 6
#property indicator_plots   5

#property indicator_label1  "Canal máxima"
#property indicator_type1   DRAW_LINE
#property indicator_color1  clrDodgerBlue
#property indicator_style1  STYLE_SOLID
#property indicator_width1  1

#property indicator_label2  "Canal mínima"
#property indicator_type2   DRAW_LINE
#property indicator_color2  clrDodgerBlue
#property indicator_style2  STYLE_SOLID
#property indicator_width2  1

#property indicator_label3  "EMA da mão"
#property indicator_type3   DRAW_LINE
#property indicator_color3  clrOrange
#property indicator_style3  STYLE_DOT
#property indicator_width3  1

#property indicator_label4  "Entrada de compra"
#property indicator_type4   DRAW_ARROW
#property indicator_color4  clrLime
#property indicator_width4  2

#property indicator_label5  "Entrada de venda"
#property indicator_type5   DRAW_ARROW
#property indicator_color5  clrRed
#property indicator_width5  2

input int    InpCanal        = 20;    // Velas do canal (igual ao robô)
input int    InpATRPeriodo   = 14;    // Período do ATR
input double InpStopATR      = 2.0;   // Stop em ATR
input double InpAlvoRR       = 3.0;   // Alvo em vezes o stop
input double InpZeroAZeroR   = 1.0;   // Zero a zero quando fecha X vezes o risco a favor
input double InpTravaR       = 1.25;  // Trava de lucro quando fecha X vezes o risco a favor...
input double InpTravaNivelR  = 0.5;   // ... stop vai para a entrada + X vezes o risco
input int    InpMaoEMA       = 200;   // EMA da força da tendência
input double InpMaoLimite1   = 2.0;   // Abaixo disto (ATR) = tendência fraca
input double InpMaoLimite2   = 5.0;   // Acima disto (ATR) = tendência forte
input double InpMaoFracaPct  = 75.0;  // Mão na fraca (% do risco)
input double InpMaoMediaPct  = 100.0; // Mão na média
input double InpMaoFortePct  = 150.0; // Mão na forte
input double InpRiscoPct     = 1.0;   // Risco base do robô (% do saldo), só para o texto
input bool   InpSoPrimeiro   = true;  // Seta só no primeiro rompimento de uma sequência
input bool   InpTexto        = true;  // Mostrar o quadro do último sinal no canto do gráfico
input ENUM_BASE_CORNER InpCanto = CORNER_LEFT_LOWER;  // Canto do quadro
input int    InpFonte        = 9;     // Tamanho da letra do quadro
input color  InpCorFundo     = C'20,20,30'; // Cor do fundo do quadro
input color  InpCorTexto     = clrWhite;   // Cor do texto do quadro
input bool   InpFVG          = true;  // Desenhar as áreas de FVG (vazio entre a vela 1 e a vela 3)
input int    InpFVGVelas     = 300;   // Procurar FVG nas últimas N velas
input double InpFVGMinATR    = 0.25;  // Tamanho mínimo do FVG, em ATR (0 = todos)
input bool   InpFVGPreenchidos = false; // Mostrar também os FVG já preenchidos (cinza bem claro)
input color  InpCorFVGAlta   = C'214,245,222'; // FVG de alta aberto (verde-claro)
input color  InpCorFVGBaixa  = C'252,222,228'; // FVG de baixa aberto (rosa)
input color  InpCorFVGFeito  = C'238,238,242'; // FVG já preenchido (cinza claro)
input bool   InpFVGContorno  = false; // true = só o contorno (sem preencher), bom em fundo escuro

#define PFX "BDI_"
string fvgTxt = "";

double bufSup[], bufInf[], bufEMA[], bufCompra[], bufVenda[], bufATR[];
int hATR = INVALID_HANDLE, hEMA = INVALID_HANDLE;

int OnInit()
{
   if(InpCanal < 2 || InpATRPeriodo < 1 || InpMaoEMA < 2 || InpStopATR <= 0 || InpAlvoRR <= 0)
      return(INIT_PARAMETERS_INCORRECT);
   SetIndexBuffer(0, bufSup, INDICATOR_DATA);
   SetIndexBuffer(1, bufInf, INDICATOR_DATA);
   SetIndexBuffer(2, bufEMA, INDICATOR_DATA);
   SetIndexBuffer(3, bufCompra, INDICATOR_DATA);
   SetIndexBuffer(4, bufVenda, INDICATOR_DATA);
   SetIndexBuffer(5, bufATR, INDICATOR_CALCULATIONS);
   PlotIndexSetInteger(3, PLOT_ARROW, 233);
   PlotIndexSetInteger(4, PLOT_ARROW, 234);
   PlotIndexSetInteger(3, PLOT_ARROW_SHIFT, 15);
   PlotIndexSetInteger(4, PLOT_ARROW_SHIFT, -15);
   for(int p = 0; p < 5; p++) PlotIndexSetDouble(p, PLOT_EMPTY_VALUE, EMPTY_VALUE);
   PlotIndexSetInteger(0, PLOT_DRAW_BEGIN, InpCanal);
   PlotIndexSetInteger(1, PLOT_DRAW_BEGIN, InpCanal);
   PlotIndexSetInteger(2, PLOT_DRAW_BEGIN, InpMaoEMA);
   hATR = iATR(_Symbol, _Period, InpATRPeriodo);
   hEMA = iMA(_Symbol, _Period, InpMaoEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(hATR == INVALID_HANDLE || hEMA == INVALID_HANDLE)
   {
      Print("BlueDragonIndicador: não consegui criar o ATR ou a EMA.");
      return(INIT_FAILED);
   }
   IndicatorSetString(INDICATOR_SHORTNAME, "Blue Dragon 1.05 (" + (string)InpCanal + ")");
   IndicatorSetInteger(INDICATOR_DIGITS, _Digits);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   if(hEMA != INVALID_HANDLE) IndicatorRelease(hEMA);
   ObjectsDeleteAll(0, PFX);
   ChartRedraw();
}

// sinal da vela i (já com o canal calculado): 1 compra, -1 venda, 0 nada
int Sinal(int i, const double &close[])
{
   if(i < InpCanal || bufSup[i] == EMPTY_VALUE) return 0;
   if(close[i] > bufSup[i]) return 1;
   if(close[i] < bufInf[i]) return -1;
   return 0;
}

double Mao(double forca)
{
   if(forca < InpMaoLimite1) return InpMaoFracaPct;
   if(forca < InpMaoLimite2) return InpMaoMediaPct;
   return InpMaoFortePct;
}

string Px(double v) { return DoubleToString(v, _Digits); }

int OnCalculate(const int rates_total, const int prev_calculated, const datetime &time[],
                const double &open[], const double &high[], const double &low[], const double &close[],
                const long &tick_volume[], const long &volume[], const int &spread[])
{
   if(rates_total < InpCanal + 2) return 0;
   if(BarsCalculated(hATR) < rates_total || BarsCalculated(hEMA) < rates_total) return 0;
   int to_copy = (prev_calculated > rates_total || prev_calculated <= 0) ? rates_total : rates_total - prev_calculated + 1;
   if(CopyBuffer(hATR, 0, 0, to_copy, bufATR) <= 0) return 0;
   if(CopyBuffer(hEMA, 0, 0, to_copy, bufEMA) <= 0) return 0;

   int inicio = (prev_calculated <= 0) ? 0 : MathMax(prev_calculated - 2, 0);
   if(inicio == 0)
      for(int k = 0; k < rates_total; k++) { bufSup[k] = EMPTY_VALUE; bufInf[k] = EMPTY_VALUE; bufCompra[k] = EMPTY_VALUE; bufVenda[k] = EMPTY_VALUE; }
   for(int k = 0; k < InpMaoEMA - 1 && k < rates_total; k++) bufEMA[k] = EMPTY_VALUE;

   for(int i = inicio; i < rates_total; i++)
   {
      bufCompra[i] = EMPTY_VALUE; bufVenda[i] = EMPTY_VALUE;
      if(i < InpCanal) { bufSup[i] = EMPTY_VALUE; bufInf[i] = EMPTY_VALUE; continue; }
      double mx = high[i - InpCanal], mn = low[i - InpCanal];
      for(int j = i - InpCanal + 1; j < i; j++) { mx = MathMax(mx, high[j]); mn = MathMin(mn, low[j]); }
      bufSup[i] = mx; bufInf[i] = mn;
   }
   // setas: a vela i-1 (fechada) deu sinal -> entrada na abertura da vela i
   int ini2 = MathMax(inicio, InpCanal + 1);
   for(int i = ini2; i < rates_total; i++)
   {
      int s = Sinal(i - 1, close);
      if(s == 0) continue;
      if(InpSoPrimeiro && Sinal(i - 2, close) == s) continue;
      if(s > 0) bufCompra[i] = open[i]; else bufVenda[i] = open[i];
   }

   static datetime ultimaFVG = 0;
   if(InpFVG && time[rates_total - 1] != ultimaFVG) { FVG(rates_total, time, high, low); ultimaFVG = time[rates_total - 1]; }
   if(InpTexto) Texto(rates_total, time, close);
   return rates_total;
}

void Texto(int n, const datetime &time[], const double &close[])
{
   int L = n - 2;                               // última vela fechada
   string t = "Blue Dragon Indicador 1.05";
   if(_Period != PERIOD_H4) t += "\n!! ATENÇÃO: gráfico em " + StringSubstr(EnumToString(_Period), 7) + ". O robô usa H4: estes sinais NÃO são os do robô.";
   t += "\nÚltima vela fechada: " + TimeToString(time[L], TIME_DATE | TIME_MINUTES) + "  fechamento " + Px(close[L]);
   // último sinal (vela fechada fora do canal), procurando para trás
   int ultimo = -1;
   for(int i = L; i >= InpCanal && i > L - 500; i--) if(Sinal(i, close) != 0) { ultimo = i; break; }
   if(ultimo < 0)
      t += "\nSem sinal nas últimas 500 velas.";
   else
   {
      int d = Sinal(ultimo, close);
      double atr = bufATR[ultimo], r = InpStopATR * atr, e = close[ultimo];  // entrada real = abertura da vela seguinte
      double ema = bufEMA[ultimo];
      t += StringFormat("\nÚltimo sinal: %s na vela de %s (fechou %s %s)%s",
                        d > 0 ? "COMPRA" : "VENDA", TimeToString(time[ultimo], TIME_DATE | TIME_MINUTES),
                        d > 0 ? "acima de" : "abaixo de", Px(d > 0 ? bufSup[ultimo] : bufInf[ultimo]),
                        ultimo == L ? "  -> entrada na abertura da vela atual" : "");
      t += "\n  Entrada ~" + Px(e) + "   stop " + Px(e - d * r) + " (" + DoubleToString(InpStopATR, 1) + " ATR = " + Px(r) + ")   alvo " + Px(e + d * InpAlvoRR * r);
      t += "\n  Zero a zero quando uma vela fechar em " + Px(e + d * InpZeroAZeroR * r) +
           "   trava de lucro (stop " + Px(e + d * InpTravaNivelR * r) + ") quando fechar em " + Px(e + d * InpTravaR * r);
      if(ema != EMPTY_VALUE && ema > 0 && atr > 0)
      {
         double f = (e - ema) / atr * d, m = Mao(f);
         t += StringFormat("\n  Força da tendência: %.1f ATR da EMA%d a favor -> mão 1.12 de %.0f%% (risco %.2f%%; a 1.11 usa %.2f%%)",
                           f, InpMaoEMA, m, InpRiscoPct * m / 100.0, InpRiscoPct);
      }
   }
   if(InpFVG) t += fvgTxt;
   t += "\nPara comprar: fechar acima de " + Px(bufSup[n - 1]) + "   Para vender: fechar abaixo de " + Px(bufInf[n - 1]);
   t += "\nSetas = sinal puro; o robô pode não abrir (2 posições, lado contrário ou posição ainda no risco).";
   Quadro(t);
}

// quadro com fundo: um retângulo e uma linha de texto por linha (OBJ_LABEL não quebra linha)
void Quadro(string t)
{
   string L[];
   int n = StringSplit(t, '\n', L);
   int maxc = 0;
   for(int i = 0; i < n; i++) maxc = MathMax(maxc, StringLen(L[i]));
   // largura: mede o texto com a fonte do quadro; se a medida falhar, usa uma estimativa folgada
   uint lw = 0, lh = 0, wmax = 0;
   TextSetFont("Consolas", -InpFonte * 10);
   uint hmax = 0;
   for(int i = 0; i < n; i++) if(TextGetSize(L[i], lw, lh)) { wmax = MathMax(wmax, lw); hmax = MathMax(hmax, lh); }
   int larg = (int)MathMax((double)wmax * 1.15, maxc * InpFonte * 1.0) + 24;
   int alt = (int)MathMax(MathRound(InpFonte * 1.9), MathCeil(hmax * 1.3)), x0 = 10, y0 = 22;
   bool direita = (InpCanto == CORNER_RIGHT_UPPER || InpCanto == CORNER_RIGHT_LOWER);
   bool baixo   = (InpCanto == CORNER_LEFT_LOWER || InpCanto == CORNER_RIGHT_LOWER);
   string fundo = PFX + "fundo";
   if(ObjectFind(0, fundo) < 0) ObjectCreate(0, fundo, OBJ_RECTANGLE_LABEL, 0, 0, 0);
   ObjectSetInteger(0, fundo, OBJPROP_CORNER, InpCanto);
   ObjectSetInteger(0, fundo, OBJPROP_XDISTANCE, direita ? x0 + larg : x0);
   ObjectSetInteger(0, fundo, OBJPROP_YDISTANCE, baixo ? y0 + n * alt + 10 : y0);
   ObjectSetInteger(0, fundo, OBJPROP_XSIZE, larg);
   ObjectSetInteger(0, fundo, OBJPROP_YSIZE, n * alt + 10);
   ObjectSetInteger(0, fundo, OBJPROP_BGCOLOR, InpCorFundo);
   ObjectSetInteger(0, fundo, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   ObjectSetInteger(0, fundo, OBJPROP_COLOR, clrDodgerBlue);
   ObjectSetInteger(0, fundo, OBJPROP_BACK, false);
   ObjectSetInteger(0, fundo, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, fundo, OBJPROP_HIDDEN, true);
   for(int i = 0; i < 20; i++)
   {
      string nm = PFX + "l" + (string)i;
      if(i >= n) { ObjectDelete(0, nm); continue; }
      if(ObjectFind(0, nm) < 0) ObjectCreate(0, nm, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, nm, OBJPROP_CORNER, InpCanto);
      ObjectSetInteger(0, nm, OBJPROP_ANCHOR, direita ? (baixo ? ANCHOR_RIGHT_LOWER : ANCHOR_RIGHT_UPPER) : (baixo ? ANCHOR_LEFT_LOWER : ANCHOR_LEFT_UPPER));
      ObjectSetInteger(0, nm, OBJPROP_XDISTANCE, x0 + 10);
      ObjectSetInteger(0, nm, OBJPROP_YDISTANCE, baixo ? y0 + (n - i) * alt : y0 + 5 + i * alt);
      ObjectSetString(0, nm, OBJPROP_TEXT, L[i]);
      ObjectSetString(0, nm, OBJPROP_FONT, "Consolas");
      ObjectSetInteger(0, nm, OBJPROP_FONTSIZE, InpFonte);
      ObjectSetInteger(0, nm, OBJPROP_COLOR, i == 0 ? clrDodgerBlue : (StringFind(L[i], "!!") == 0 ? clrTomato : InpCorTexto));
      ObjectSetInteger(0, nm, OBJPROP_BACK, false);
      ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
      ObjectSetInteger(0, nm, OBJPROP_HIDDEN, true);
   }
   ChartRedraw();
}

// FVG (fair value gap) de 3 velas, só velas fechadas:
//  alta: mínima da vela 3 acima da máxima da vela 1 -> área entre as duas;
//  baixa: máxima da vela 3 abaixo da mínima da vela 1.
// Preenchido = o preço voltou e atravessou a área inteira. Aberto = ainda não.
void FVG(int n, const datetime &time[], const double &high[], const double &low[])
{
   ObjectsDeleteAll(0, PFX + "fvg");
   int ini = MathMax(2, n - 1 - InpFVGVelas), cont = 0;
   double px = iClose(_Symbol, _Period, 0), altaTop = 0, altaBase = 0, baixaTop = 0, baixaBase = 0;
   datetime fim = time[n - 1] + PeriodSeconds() * 3;
   for(int i = ini; i <= n - 2; i++)
   {
      for(int lado = 1; lado >= -1; lado -= 2)
      {
         double top, base;
         if(lado > 0) { if(low[i] <= high[i - 2]) continue; top = low[i]; base = high[i - 2]; }
         else         { if(high[i] >= low[i - 2]) continue; top = low[i - 2]; base = high[i]; }
         double atr = bufATR[i];
         if(InpFVGMinATR > 0 && (atr <= 0 || atr == EMPTY_VALUE || top - base < InpFVGMinATR * atr)) continue;
         int k = i + 1; bool feito = false;
         for(; k < n; k++)
            if((lado > 0 && low[k] <= base) || (lado < 0 && high[k] >= top)) { feito = true; break; }
         if(feito && !InpFVGPreenchidos) continue;
         string nm = PFX + "fvg" + (string)(cont++);
         ObjectCreate(0, nm, OBJ_RECTANGLE, 0, time[i - 2], top, feito ? time[k] : fim, base);
         ObjectSetInteger(0, nm, OBJPROP_COLOR, feito ? InpCorFVGFeito : (lado > 0 ? InpCorFVGAlta : InpCorFVGBaixa));
         ObjectSetInteger(0, nm, OBJPROP_FILL, !InpFVGContorno);
         ObjectSetInteger(0, nm, OBJPROP_BACK, true);
         ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
         ObjectSetInteger(0, nm, OBJPROP_HIDDEN, true);
         ObjectSetString(0, nm, OBJPROP_TOOLTIP, StringFormat("FVG de %s %s (%s a %s)%s", lado > 0 ? "alta" : "baixa",
                         TimeToString(time[i - 1], TIME_DATE | TIME_MINUTES), Px(base), Px(top), feito ? ", já preenchido" : ", aberto"));
         if(!feito)
         {  // o aberto mais perto do preço: de alta abaixo do preço, de baixa acima
            if(lado > 0 && top <= px && top > altaTop) { altaTop = top; altaBase = base; }
            if(lado < 0 && base >= px && (baixaBase == 0 || base < baixaBase)) { baixaBase = base; baixaTop = top; }
         }
      }
   }
   fvgTxt = "\nFVG aberto mais perto:  de alta (abaixo) " + (altaTop > 0 ? Px(altaBase) + "-" + Px(altaTop) : "nenhum") +
            "   de baixa (acima) " + (baixaBase > 0 ? Px(baixaBase) + "-" + Px(baixaTop) : "nenhum");
   ChartRedraw();
}
