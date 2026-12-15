//+------------------------------------------------------------------+
//| RoboMesa.mq5                                                      |
//| Robô que alimenta a Mesa de pesquisa de trading.                  |
//|                                                                   |
//| A cada 15 minutos, grava os preços dos últimos dias do ativo      |
//| principal e dos ativos-guia num único arquivo:                    |
//|   ...\MetaQuotes\Terminal\Common\Files\MesaTrading\               |
//|      mesa_ultimos_dias.csv                                        |
//| O Google Drive para computador sincroniza essa pasta, e o Claude  |
//| lê o arquivo no Drive todo dia de manhã para atualizar a Mesa.    |
//|                                                                   |
//| SÓ LÊ PREÇOS. NÃO ENVIA, ALTERA NEM FECHA ORDENS.                 |
//|                                                                   |
//| Instalação (uma vez):                                             |
//| 1. MT5: Arquivo → Abrir pasta de dados → MQL5 → Experts.          |
//|    Copie este arquivo para lá.                                    |
//| 2. Abra o MetaEditor (F4), abra o arquivo e clique em Compilar.   |
//| 3. No MT5, painel Navegador → Consultores Especialistas: arraste  |
//|    "RoboMesa" para um gráfico qualquer e clique em OK.            |
//|    O MT5 precisa ficar aberto para o robô trabalhar.              |
//+------------------------------------------------------------------+
#property strict

input string          Principal = "XAUUSD";
input string          Guias     = "USDJPY,XAGUSD,NAS100,EURUSD,GBPUSD,USDCAD,USDCHF,USDSEK";
input ENUM_TIMEFRAMES Tempo     = PERIOD_M5;
input int             Dias      = 3;     // dias de histórico em cada arquivo
input int             Minutos   = 15;    // intervalo entre gravações

struct Serie
  {
   string            sym;
   int               dig;
   MqlRates          r[];
   int               k;
  };

string Pasta = "MesaTrading";
string Arquivo = "MesaTrading\\mesa_ultimos_dias.csv";

int OnInit()
  {
   FolderCreate(Pasta,FILE_COMMON);
   Exportar();
   EventSetTimer(MathMax(1,Minutos)*60);
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
  }

void OnTick() {}

void OnTimer()
  {
   Exportar();
  }

void Exportar()
  {
   datetime agora = TimeCurrent();
   datetime de = agora - (datetime)Dias*86400;
   int per = PeriodSeconds(Tempo);

   SymbolSelect(Principal,true);
   MqlRates m[];
   int n = CopyRates(Principal,Tempo,de,agora,m);
   if(n<=0)
     {
      Print("RoboMesa: sem barras de ",Principal,". Confira o nome do ativo. Erro ",GetLastError());
      return;
     }
   int digP = (int)SymbolInfoInteger(Principal,SYMBOL_DIGITS);

   string lista[];
   int ng = StringSplit(Guias,',',lista);
   Serie s[];
   int ns = 0;
   for(int j=0;j<ng;j++)
     {
      string g = lista[j];
      StringTrimLeft(g);
      StringTrimRight(g);
      if(StringLen(g)==0 || g==Principal)
         continue;
      if(!SymbolSelect(g,true))
        {
         Print("RoboMesa: ",g," não existe nesta corretora; ignorado.");
         continue;
        }
      ArrayResize(s,ns+1);
      s[ns].sym = g;
      s[ns].dig = (int)SymbolInfoInteger(g,SYMBOL_DIGITS);
      s[ns].k = 0;
      if(CopyRates(g,Tempo,de,agora,s[ns].r)<=0)
        {
         Print("RoboMesa: sem barras de ",g,"; ignorado.");
         continue;
        }
      ns++;
     }

   int h = FileOpen(Arquivo,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(h==INVALID_HANDLE)
     {
      Print("RoboMesa: não consegui gravar o arquivo. Erro ",GetLastError());
      return;
     }
   string cab = "time\t"+Principal+"_O\t"+Principal+"_H\t"+Principal+"_L\t"+Principal+"_C\t"+Principal+"_S";
   for(int j=0;j<ns;j++)
      cab += "\t"+s[j].sym;
   FileWriteString(h,cab+"\r\n");

   int linhas = 0;
   for(int i=0;i<n;i++)
     {
      if(m[i].time+per>agora)
         continue; // barra ainda em formação
      string l = TimeToString(m[i].time,TIME_DATE|TIME_SECONDS)+"\t"+
                 DoubleToString(m[i].open,digP)+"\t"+DoubleToString(m[i].high,digP)+"\t"+
                 DoubleToString(m[i].low,digP)+"\t"+DoubleToString(m[i].close,digP)+"\t"+
                 IntegerToString(m[i].spread);
      for(int j=0;j<ns;j++)
        {
         int sz = ArraySize(s[j].r);
         while(s[j].k<sz && s[j].r[s[j].k].time<m[i].time)
            s[j].k++;
         if(s[j].k<sz && s[j].r[s[j].k].time==m[i].time)
            l += "\t"+DoubleToString(s[j].r[s[j].k].close,s[j].dig);
         else
            l += "\t";
        }
      FileWriteString(h,l+"\r\n");
      linhas++;
     }
   FileClose(h);
   Print("RoboMesa: ",linhas," barras gravadas em Common\\Files\\",Arquivo);
  }
//+------------------------------------------------------------------+
