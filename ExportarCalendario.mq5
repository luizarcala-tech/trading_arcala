//+------------------------------------------------------------------+
//| ExportarCalendario.mq5                                            |
//| Exporta o calendário econômico do próprio MetaTrader 5 para CSV,  |
//| para a Mesa de pesquisa de trading ler as notícias reais.         |
//|                                                                   |
//| Como usar:                                                        |
//| 1. No MT5: Arquivo → Abrir pasta de dados → MQL5 → Scripts.       |
//|    Copie este arquivo para lá.                                    |
//| 2. No MT5, abra o MetaEditor (F4), abra o arquivo e clique em     |
//|    Compilar (F7).                                                 |
//| 3. Volte ao MT5, painel Navegador → Scripts, arraste              |
//|    "ExportarCalendario" para qualquer gráfico e clique em OK.     |
//| 4. O arquivo calendario_mt5.csv fica em                           |
//|    Arquivo → Abrir pasta de dados → MQL5 → Files.                 |
//|                                                                   |
//| Só lê dados. Não envia ordens.                                    |
//+------------------------------------------------------------------+
#property script_show_inputs
#property strict

input int    DiasAtras      = 365;               // Dias de histórico
input int    DiasAFrente    = 14;                // Dias de agenda futura
input string Moedas         = "USD,EUR,GBP,JPY,CNY"; // Moedas (vazio = todas)
input int    ImportanciaMin = 2;                 // 1 baixa, 2 média, 3 alta

string Val(const long v)
  {
   if(v==LONG_MIN)
      return "";
   return DoubleToString((double)v/1000000.0,4);
  }

int Nivel(const ENUM_CALENDAR_EVENT_IMPORTANCE imp)
  {
   if(imp==CALENDAR_IMPORTANCE_HIGH)
      return 3;
   if(imp==CALENDAR_IMPORTANCE_MODERATE)
      return 2;
   if(imp==CALENDAR_IMPORTANCE_LOW)
      return 1;
   return 0;
  }

bool MoedaOk(const string cur)
  {
   if(StringLen(Moedas)==0)
      return true;
   string lista[];
   int n=StringSplit(Moedas,',',lista);
   for(int i=0;i<n;i++)
     {
      string m=lista[i];
      StringTrimLeft(m);
      StringTrimRight(m);
      if(m==cur)
         return true;
     }
   return false;
  }

void OnStart()
  {
   datetime agora=TimeTradeServer();
   datetime de=agora-(datetime)DiasAtras*86400;
   datetime ate=agora+(datetime)DiasAFrente*86400;
   long offset=(long)(TimeTradeServer()-TimeGMT()); // fuso do servidor, em segundos

   MqlCalendarValue valores[];
   if(CalendarValueHistory(valores,de,ate)<=0)
     {
      Print("Não consegui ler o calendário. Erro ",GetLastError(),
            ". Confira se o MT5 está conectado e se o calendário aparece na aba Calendário.");
      return;
     }

   int h=FileOpen("calendario_mt5.csv",FILE_WRITE|FILE_TXT|FILE_ANSI);
   if(h==INVALID_HANDLE)
     {
      Print("Não consegui criar o arquivo. Erro ",GetLastError());
      return;
     }
   FileWriteString(h,"time\ttime_gmt\tcurrency\timportance\tevent\tactual\tforecast\tprevious\r\n");

   int gravados=0;
   for(int i=0;i<ArraySize(valores);i++)
     {
      MqlCalendarEvent ev;
      if(!CalendarEventById(valores[i].event_id,ev))
         continue;
      if(Nivel(ev.importance)<ImportanciaMin)
         continue;
      MqlCalendarCountry pais;
      if(!CalendarCountryById(ev.country_id,pais))
         continue;
      if(!MoedaOk(pais.currency))
         continue;

      string nome=ev.name;
      StringReplace(nome,"\t"," ");
      datetime t=valores[i].time;
      datetime tg=(datetime)((long)t-offset);
      string linha=TimeToString(t,TIME_DATE|TIME_SECONDS)+"\t"+
                   TimeToString(tg,TIME_DATE|TIME_SECONDS)+"\t"+
                   pais.currency+"\t"+
                   IntegerToString(Nivel(ev.importance))+"\t"+
                   nome+"\t"+
                   Val(valores[i].actual_value)+"\t"+
                   Val(valores[i].forecast_value)+"\t"+
                   Val(valores[i].prev_value)+"\r\n";
      FileWriteString(h,linha);
      gravados++;
     }
   FileClose(h);
   Print("Calendário exportado: ",gravados," notícias em MQL5\\Files\\calendario_mt5.csv");
  }
//+------------------------------------------------------------------+
