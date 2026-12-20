//+------------------------------------------------------------------+
//| ExportadorMesa.mq5  (v1.00, 20/12/2026)                          |
//| Robô (EA) do MT5 que SÓ LÊ dados e grava em texto na pasta       |
//| Common\Files\MesaTrading, para o Google Drive levar à Mesa.      |
//| Faz o mesmo que o exportar_diario.py (Windows), mas roda dentro  |
//| do próprio MT5: serve para o MT5 do Mac, onde a biblioteca       |
//| MetaTrader5 do Python não existe.                                |
//|                                                                  |
//| Grava (separado por tab, mesmos nomes e colunas do .py):         |
//|  dados/barras/<TEMPO>/<ANO>/<ATIVO>_<TEMPO>_<ANO>.csv            |
//|      velas fechadas no formato do export Símbolos > Barras       |
//|  dados/simbolos.csv           lista de ativos da corretora       |
//|  conta/negocios_<conta>.csv   todos os negócios (deals)          |
//|  conta/posicoes_<conta>.csv   posições fechadas, uma por linha   |
//|  conta/abertas_<conta>.csv    posições abertas agora             |
//|  conta/conta_<conta>.csv      saldo e patrimônio, 1 linha/vez    |
//|  exportar_log.txt e ultima_exportacao.json                       |
//|                                                                  |
//| Incremental: guarda a última vela gravada de cada série em       |
//| dados/estado_barras.txt. Não abre, não muda e não fecha ordens.  |
//| Não precisa do botão Algo Trading ligado.                        |
//| Ainda não compilado num MT5 real.                                |
//+------------------------------------------------------------------+
#property copyright "Mesa de pesquisa de trading"
#property version   "1.00"
#property description "Exportador da Mesa 1.00: só lê preços, operações e conta e grava em Common\\Files\\MesaTrading."

#define VERSAO "1.00"
#define PASTA  "MesaTrading"

input int    InpHoras         = 6;        // Exportar a cada X horas (com o MT5 aberto)
input string InpTempos        = "H4,D1";  // Tempos de TODOS os ativos (M1,M5,M15,M30,H1,H4,D1)
input string InpAtivos        = "";       // Só estes ativos nos tempos longos, separados por vírgula (vazio = todos da corretora)
input string InpDetalhe       = "M5";     // Tempo curto dos ativos operados (vazio = desliga)
input string InpDetalheAtivos = "XAUUSD"; // Ativos que sempre têm o tempo curto
input int    InpOperadosDias  = 60;       // Também o tempo curto dos ativos negociados nestes últimos dias (0 = desliga)
input int    InpMaxVelas      = 100000;   // Máximo de velas na primeira carga de cada série
input int    InpLote          = 15;       // Séries por passo (menos = MT5 mais leve durante a exportação)
input bool   InpConta         = true;     // Exportar operações e conta
input bool   InpPrecos        = true;     // Exportar velas

// ---------------------------------------------------------------- estado
string   gChave[];  long gUltimo[];          // última vela gravada de cada série (ativo|tempo)
string   gTarSym[]; string gTarTf[];         // fila de séries desta exportação
string   gLigados[];                         // ativos que este robô pôs na Observação do Mercado
int      gProx = 0;
bool     gRodando = false;
datetime gProxima = 0;
datetime gInicio = 0;
long     gVelas = 0;
int      gAvisos = 0, gErros = 0, gPendentes = 0;
string   gUltAvisos = "";
string   gOperados[];                        // ativos negociados nos últimos dias (da exportação da conta)

// ---------------------------------------------------------------- utilidades
string Limpo(string s)
{
   string r = s;
   StringReplace(r, "\t", " "); StringReplace(r, "\r", " "); StringReplace(r, "\n", " ");
   StringTrimLeft(r); StringTrimRight(r);
   return(r);
}

string NomeArquivo(string s)
{
   string r = s;
   string ruins[] = {"\\", "/", ":", "*", "?", "\"", "<", ">", "|", " "};
   for(int i = 0; i < ArraySize(ruins); i++) StringReplace(r, ruins[i], "_");
   return(r);
}

string Hora(datetime t) { return(TimeToString(t, TIME_DATE | TIME_SECONDS)); }  // AAAA.MM.DD HH:MM:SS

void CriarPastas(string caminho)
{
   string partes[];
   int n = StringSplit(caminho, '\\', partes);
   string atual = "";
   for(int i = 0; i < n; i++)
   {
      if(partes[i] == "") continue;
      atual = (atual == "") ? partes[i] : atual + "\\" + partes[i];
      if(!FolderCreate(atual, FILE_COMMON)) { /* já existe ou não pôde: o FileOpen avisa */ }
   }
}

void Log(string msg, string tipo = "")
{
   string linha = TimeToString(TimeLocal(), TIME_DATE | TIME_SECONDS) + " " + (tipo != "" ? tipo + ": " : "") + msg;
   Print("ExportadorMesa: ", linha);
   if(tipo == "AVISO") { gAvisos++; if(gAvisos <= 30) gUltAvisos += (gUltAvisos == "" ? "" : " | ") + msg; }
   if(tipo == "ERRO")  { gErros++;  if(gErros  <= 30) gUltAvisos += (gUltAvisos == "" ? "" : " | ") + "ERRO " + msg; }
   int h = FileOpen(PASTA + "\\exportar_log.txt", FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, '\t', CP_UTF8);
   if(h == INVALID_HANDLE) return;
   FileSeek(h, 0, SEEK_END);
   FileWriteString(h, linha + "\n");
   FileClose(h);
}

// Grava o texto inteiro num arquivo temporário e troca pelo definitivo (o Drive nunca pega o arquivo pela metade)
bool GravarTudo(string nome, string texto)
{
   string tmp = nome + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON, '\t', CP_UTF8);
   if(h == INVALID_HANDLE) { Log("não abri " + tmp + " (erro " + (string)GetLastError() + ")", "ERRO"); return(false); }
   FileWriteString(h, texto);
   FileClose(h);
   if(!FileMove(tmp, FILE_COMMON, nome, FILE_COMMON | FILE_REWRITE))
   {
      Log("não troquei " + nome + " (erro " + (string)GetLastError() + ")", "ERRO");
      return(false);
   }
   return(true);
}

bool Acrescentar(string nome, string cabecalho, string texto)
{
   bool novo = !FileIsExist(nome, FILE_COMMON);
   int h = FileOpen(nome, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, '\t', CP_UTF8);
   if(h == INVALID_HANDLE) { Log("não abri " + nome + " (erro " + (string)GetLastError() + ")", "ERRO"); return(false); }
   FileSeek(h, 0, SEEK_END);
   if(novo && cabecalho != "") FileWriteString(h, cabecalho);
   FileWriteString(h, texto);
   FileClose(h);
   return(true);
}

bool TempoDeTexto(string s, ENUM_TIMEFRAMES &tf)
{
   if(s == "M1")  { tf = PERIOD_M1;  return(true); }
   if(s == "M5")  { tf = PERIOD_M5;  return(true); }
   if(s == "M15") { tf = PERIOD_M15; return(true); }
   if(s == "M30") { tf = PERIOD_M30; return(true); }
   if(s == "H1")  { tf = PERIOD_H1;  return(true); }
   if(s == "H4")  { tf = PERIOD_H4;  return(true); }
   if(s == "D1")  { tf = PERIOD_D1;  return(true); }
   return(false);
}

int Lista(string texto, string &saida[])
{
   ArrayResize(saida, 0);
   string p[];
   int n = StringSplit(texto, ',', p);
   for(int i = 0; i < n; i++)
   {
      string x = p[i]; StringTrimLeft(x); StringTrimRight(x);
      if(x != "") { int k = ArraySize(saida); ArrayResize(saida, k + 1); saida[k] = x; }
   }
   return(ArraySize(saida));
}

bool Contem(string &arr[], string v)
{
   for(int i = 0; i < ArraySize(arr); i++) if(arr[i] == v) return(true);
   return(false);
}

void Juntar(string &arr[], string v) { if(!Contem(arr, v)) { int k = ArraySize(arr); ArrayResize(arr, k + 1); arr[k] = v; } }

// ---------------------------------------------------------------- estado das séries
string ArqEstado() { return(PASTA + "\\dados\\estado_barras.txt"); }

void LerEstado()
{
   ArrayResize(gChave, 0); ArrayResize(gUltimo, 0);
   if(!FileIsExist(ArqEstado(), FILE_COMMON)) return;
   int h = FileOpen(ArqEstado(), FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ, '\t', CP_UTF8);
   if(h == INVALID_HANDLE) return;
   while(!FileIsEnding(h))
   {
      string l = FileReadString(h);
      string p[];
      if(StringSplit(l, '\t', p) == 2)
      {
         int k = ArraySize(gChave); ArrayResize(gChave, k + 1); ArrayResize(gUltimo, k + 1);
         gChave[k] = p[0]; gUltimo[k] = StringToInteger(p[1]);
      }
   }
   FileClose(h);
}

void GravarEstado()
{
   string t = "";
   for(int i = 0; i < ArraySize(gChave); i++) t += gChave[i] + "\t" + (string)gUltimo[i] + "\n";
   GravarTudo(ArqEstado(), t);
}

long UltimoDe(string chave)
{
   for(int i = 0; i < ArraySize(gChave); i++) if(gChave[i] == chave) return(gUltimo[i]);
   return(0);
}

void MarcarUltimo(string chave, long t)
{
   for(int i = 0; i < ArraySize(gChave); i++) if(gChave[i] == chave) { gUltimo[i] = t; return; }
   int k = ArraySize(gChave); ArrayResize(gChave, k + 1); ArrayResize(gUltimo, k + 1);
   gChave[k] = chave; gUltimo[k] = t;
}

// ---------------------------------------------------------------- velas
string CAB_BARRAS = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n";

// Acrescenta as velas fechadas novas de um ativo num tempo. Devolve o número de velas gravadas (-1 = tentar de novo depois).
int BaixarSerie(string sym, string tfTxt)
{
   ENUM_TIMEFRAMES tf;
   if(!TempoDeTexto(tfTxt, tf)) return(0);
   if(!SymbolInfoInteger(sym, SYMBOL_SELECT))
   {
      if(!SymbolSelect(sym, true)) { Log(sym + ": não pôde ser ativado na Observação do Mercado", "AVISO"); return(0); }
      Juntar(gLigados, sym);
   }
   string chave = sym + "|" + tfTxt;
   long ultimo = UltimoDe(chave);
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n;
   if(ultimo == 0) n = CopyRates(sym, tf, 0, InpMaxVelas, r);
   else            n = CopyRates(sym, tf, (datetime)ultimo, TimeCurrent() + 86400, r);
   if(n <= 0) { gPendentes++; return(-1); }   // histórico ainda carregando: entra na próxima exportação
   if(ultimo == 0 && n >= InpMaxVelas)
      Log(sym + " " + tfTxt + ": veio o máximo de " + (string)InpMaxVelas + " velas; o histórico pode estar cortado. " +
          "Em Ferramentas > Opções > Gráficos, ponha 'Máx. de barras no gráfico' em Ilimitado.", "AVISO");
   // não grava a vela que ainda está se formando
   if(r[n - 1].time + PeriodSeconds(tf) > TimeCurrent()) n--;
   int dig = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   int gravadas = 0, anoAtual = -1;
   string bloco = "";
   long novoUltimo = ultimo;
   for(int i = 0; i < n; i++)
   {
      if((long)r[i].time <= ultimo) continue;
      MqlDateTime dt; TimeToStruct(r[i].time, dt);
      if(dt.year != anoAtual && bloco != "")
      {
         if(!GravarAno(sym, tfTxt, anoAtual, bloco)) return(gravadas);
         MarcarUltimo(chave, novoUltimo);
         bloco = "";
      }
      anoAtual = dt.year;
      bloco += TimeToString(r[i].time, TIME_DATE) + "\t" + TimeToString(r[i].time, TIME_SECONDS) + "\t" +
               DoubleToString(r[i].open, dig) + "\t" + DoubleToString(r[i].high, dig) + "\t" +
               DoubleToString(r[i].low, dig) + "\t" + DoubleToString(r[i].close, dig) + "\t" +
               (string)r[i].tick_volume + "\t" + (string)r[i].real_volume + "\t" + (string)r[i].spread + "\n";
      novoUltimo = (long)r[i].time;
      gravadas++;
   }
   if(bloco != "")
   {
      if(!GravarAno(sym, tfTxt, anoAtual, bloco)) return(gravadas);
      MarcarUltimo(chave, novoUltimo);
   }
   return(gravadas);
}

bool GravarAno(string sym, string tfTxt, int ano, string bloco)
{
   string dir = PASTA + "\\dados\\barras\\" + tfTxt + "\\" + (string)ano;
   CriarPastas(dir);
   return(Acrescentar(dir + "\\" + NomeArquivo(sym) + "_" + tfTxt + "_" + (string)ano + ".csv", CAB_BARRAS, bloco));
}

void ExportarSimbolos()
{
   string t = "ativo\tdescricao\tcaminho\tdigitos\tmoeda_base\tmoeda_lucro\tcontrato\n";
   int total = SymbolsTotal(false);
   for(int i = 0; i < total; i++)
   {
      string s = SymbolName(i, false);
      t += Limpo(s) + "\t" + Limpo(SymbolInfoString(s, SYMBOL_DESCRIPTION)) + "\t" + Limpo(SymbolInfoString(s, SYMBOL_PATH)) + "\t" +
           (string)SymbolInfoInteger(s, SYMBOL_DIGITS) + "\t" + SymbolInfoString(s, SYMBOL_CURRENCY_BASE) + "\t" +
           SymbolInfoString(s, SYMBOL_CURRENCY_PROFIT) + "\t" + DoubleToString(SymbolInfoDouble(s, SYMBOL_TRADE_CONTRACT_SIZE), 2) + "\n";
   }
   GravarTudo(PASTA + "\\dados\\simbolos.csv", t);
}

// ---------------------------------------------------------------- conta e operações
string NomeTipo(long t)
{
   if(t == DEAL_TYPE_BUY) return("buy");
   if(t == DEAL_TYPE_SELL) return("sell");
   if(t == DEAL_TYPE_BALANCE) return("balance");
   if(t == DEAL_TYPE_CREDIT) return("credit");
   return("outro_" + (string)t);
}

string NomeEntrada(long e)
{
   if(e == DEAL_ENTRY_IN) return("in");
   if(e == DEAL_ENTRY_OUT) return("out");
   if(e == DEAL_ENTRY_INOUT) return("inout");
   if(e == DEAL_ENTRY_OUT_BY) return("out_by");
   return((string)e);
}

string Num(double v, int d = 2) { return(DoubleToString(v, d)); }

void ExportarConta()
{
   string login = (string)AccountInfoInteger(ACCOUNT_LOGIN);
   CriarPastas(PASTA + "\\conta");
   if(!HistorySelect(0, TimeCurrent() + 86400)) { Log("histórico de negócios não veio (erro " + (string)GetLastError() + ")", "AVISO"); return; }
   int n = HistoryDealsTotal();
   // guarda os negócios em memória para montar as posições
   ulong  tk[];  long pid[]; long tipo[]; long ent[]; string sym[]; double vol[]; double prc[];
   double luc[]; double swp[]; double com[]; long mag[]; string cmt[]; datetime hr[]; double sl[]; double tp[];
   ArrayResize(tk, n); ArrayResize(pid, n); ArrayResize(tipo, n); ArrayResize(ent, n); ArrayResize(sym, n);
   ArrayResize(vol, n); ArrayResize(prc, n); ArrayResize(luc, n); ArrayResize(swp, n); ArrayResize(com, n);
   ArrayResize(mag, n); ArrayResize(cmt, n); ArrayResize(hr, n); ArrayResize(sl, n); ArrayResize(tp, n);
   string neg = "ticket\tordem\tposicao\thorario\ttipo\tentrada\tativo\tvolume\tpreco\tlucro\tswap\tcomissao\ttaxa\tmagico\tcomentario\tmotivo\tsl\ttp\n";
   datetime corte = TimeCurrent() - (datetime)(InpOperadosDias * 86400);
   ArrayResize(gOperados, 0);
   for(int i = 0; i < n; i++)
   {
      ulong t = HistoryDealGetTicket(i);
      tk[i] = t;
      long ordem = HistoryDealGetInteger(t, DEAL_ORDER);
      pid[i]  = HistoryDealGetInteger(t, DEAL_POSITION_ID);
      tipo[i] = HistoryDealGetInteger(t, DEAL_TYPE);
      ent[i]  = HistoryDealGetInteger(t, DEAL_ENTRY);
      hr[i]   = (datetime)HistoryDealGetInteger(t, DEAL_TIME);
      sym[i]  = HistoryDealGetString(t, DEAL_SYMBOL);
      vol[i]  = HistoryDealGetDouble(t, DEAL_VOLUME);
      prc[i]  = HistoryDealGetDouble(t, DEAL_PRICE);
      luc[i]  = HistoryDealGetDouble(t, DEAL_PROFIT);
      swp[i]  = HistoryDealGetDouble(t, DEAL_SWAP);
      double taxa = HistoryDealGetDouble(t, DEAL_FEE);
      com[i]  = HistoryDealGetDouble(t, DEAL_COMMISSION) + taxa;
      mag[i]  = HistoryDealGetInteger(t, DEAL_MAGIC);
      cmt[i]  = Limpo(HistoryDealGetString(t, DEAL_COMMENT));
      sl[i] = 0; tp[i] = 0;
      if(ordem > 0) { sl[i] = HistoryOrderGetDouble((ulong)ordem, ORDER_SL); tp[i] = HistoryOrderGetDouble((ulong)ordem, ORDER_TP); }
      int dig = (sym[i] != "") ? (int)SymbolInfoInteger(sym[i], SYMBOL_DIGITS) : 2;
      neg += (string)t + "\t" + (string)ordem + "\t" + (string)pid[i] + "\t" + Hora(hr[i]) + "\t" + NomeTipo(tipo[i]) + "\t" +
             NomeEntrada(ent[i]) + "\t" + sym[i] + "\t" + Num(vol[i]) + "\t" + Num(prc[i], dig) + "\t" + Num(luc[i]) + "\t" +
             Num(swp[i]) + "\t" + Num(com[i] - taxa) + "\t" + Num(taxa) + "\t" + (string)mag[i] + "\t" + cmt[i] + "\t" +
             (string)HistoryDealGetInteger(t, DEAL_REASON) + "\t" + (sl[i] > 0 ? Num(sl[i], dig) : "") + "\t" + (tp[i] > 0 ? Num(tp[i], dig) : "") + "\n";
      if((tipo[i] == DEAL_TYPE_BUY || tipo[i] == DEAL_TYPE_SELL) && hr[i] >= corte && sym[i] != "") Juntar(gOperados, sym[i]);
   }
   GravarTudo(PASTA + "\\conta\\negocios_" + login + ".csv", neg);

   // posições fechadas: junta entradas e saídas pelo número da posição
   string pos = "Posicao\tAbertura\tFechamento\tAtivo\tTipo\tVolume\tPreco\tPrecoSaida\tSL\tTP\tLucro\tSwap\tComissao\tRobo\tMagico\n";
   long feitos[]; int nPos = 0;
   for(int i = 0; i < n; i++)
   {
      if(pid[i] <= 0 || ent[i] != DEAL_ENTRY_IN || (tipo[i] != DEAL_TYPE_BUY && tipo[i] != DEAL_TYPE_SELL)) continue;
      bool ja = false;
      for(int k = 0; k < ArraySize(feitos); k++) if(feitos[k] == pid[i]) { ja = true; break; }
      if(ja) continue;
      int kf = ArraySize(feitos); ArrayResize(feitos, kf + 1); feitos[kf] = pid[i];
      double vIn = 0, vOut = 0, pIn = 0, pOut = 0, L = 0, S = 0, C = 0; datetime fim = 0;
      for(int j = 0; j < n; j++)
      {
         if(pid[j] != pid[i] || (tipo[j] != DEAL_TYPE_BUY && tipo[j] != DEAL_TYPE_SELL)) continue;
         L += luc[j]; S += swp[j]; C += com[j];
         if(ent[j] == DEAL_ENTRY_IN) { vIn += vol[j]; pIn += prc[j] * vol[j]; }
         else { vOut += vol[j]; pOut += prc[j] * vol[j]; if(hr[j] > fim) fim = hr[j]; }
      }
      if(vIn <= 0 || vOut + 1e-9 < vIn) continue;   // ainda aberta
      int dig = (int)SymbolInfoInteger(sym[i], SYMBOL_DIGITS);
      string robo = (cmt[i] != "") ? cmt[i] : (mag[i] != 0 ? "Magico " + (string)mag[i] : "Manual (sem robô)");
      pos += (string)pid[i] + "\t" + Hora(hr[i]) + "\t" + Hora(fim) + "\t" + sym[i] + "\t" + (tipo[i] == DEAL_TYPE_BUY ? "compra" : "venda") + "\t" +
             Num(vIn) + "\t" + Num(pIn / vIn, dig) + "\t" + Num(pOut / vOut, dig) + "\t" + (sl[i] > 0 ? Num(sl[i], dig) : "") + "\t" +
             (tp[i] > 0 ? Num(tp[i], dig) : "") + "\t" + Num(L) + "\t" + Num(S) + "\t" + Num(C) + "\t" + robo + "\t" + (string)mag[i] + "\n";
      nPos++;
   }
   GravarTudo(PASTA + "\\conta\\posicoes_" + login + ".csv", pos);

   // posições abertas agora
   string ab = "ticket\thorario\tativo\ttipo\tvolume\tpreco\tsl\ttp\tpreco_atual\tswap\tlucro\tmagico\tcomentario\n";
   int nAb = PositionsTotal();
   for(int i = 0; i < nAb; i++)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      string s = PositionGetString(POSITION_SYMBOL);
      int dig = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
      ab += (string)t + "\t" + Hora((datetime)PositionGetInteger(POSITION_TIME)) + "\t" + s + "\t" +
            (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? "compra" : "venda") + "\t" + Num(PositionGetDouble(POSITION_VOLUME)) + "\t" +
            Num(PositionGetDouble(POSITION_PRICE_OPEN), dig) + "\t" + Num(PositionGetDouble(POSITION_SL), dig) + "\t" +
            Num(PositionGetDouble(POSITION_TP), dig) + "\t" + Num(PositionGetDouble(POSITION_PRICE_CURRENT), dig) + "\t" +
            Num(PositionGetDouble(POSITION_SWAP)) + "\t" + Num(PositionGetDouble(POSITION_PROFIT)) + "\t" +
            (string)PositionGetInteger(POSITION_MAGIC) + "\t" + Limpo(PositionGetString(POSITION_COMMENT)) + "\n";
   }
   GravarTudo(PASTA + "\\conta\\abertas_" + login + ".csv", ab);

   // saldo e patrimônio (uma linha por exportação)
   bool demo = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);
   string cab = "data_hora\tservidor\tmoeda\ttipo\talavancagem\tsaldo\tcredito\tpatrimonio\tmargem\tmargem_livre\tnivel_margem\tlucro_aberto\tposicoes_abertas\n";
   string linha = TimeToString(TimeLocal(), TIME_DATE | TIME_SECONDS) + "\t" + AccountInfoString(ACCOUNT_SERVER) + "\t" + AccountInfoString(ACCOUNT_CURRENCY) + "\t" +
                  (demo ? "DEMO" : "REAL") + "\t" + (string)AccountInfoInteger(ACCOUNT_LEVERAGE) + "\t" + Num(AccountInfoDouble(ACCOUNT_BALANCE)) + "\t" +
                  Num(AccountInfoDouble(ACCOUNT_CREDIT)) + "\t" + Num(AccountInfoDouble(ACCOUNT_EQUITY)) + "\t" + Num(AccountInfoDouble(ACCOUNT_MARGIN)) + "\t" +
                  Num(AccountInfoDouble(ACCOUNT_MARGIN_FREE)) + "\t" + Num(AccountInfoDouble(ACCOUNT_MARGIN_LEVEL)) + "\t" + Num(AccountInfoDouble(ACCOUNT_PROFIT)) + "\t" +
                  (string)nAb + "\n";
   Acrescentar(PASTA + "\\conta\\conta_" + login + ".csv", cab, linha);
   Log("conta " + login + ": " + (string)n + " negócios, " + (string)nPos + " posições fechadas, " + (string)nAb + " abertas, saldo " + Num(AccountInfoDouble(ACCOUNT_BALANCE)));
}

// ---------------------------------------------------------------- ciclo
void Iniciar()
{
   gRodando = true; gInicio = TimeLocal(); gVelas = 0; gAvisos = 0; gErros = 0; gPendentes = 0; gUltAvisos = ""; gProx = 0;
   CriarPastas(PASTA + "\\dados\\barras");
   Log("início v" + VERSAO + ": conta " + (string)AccountInfoInteger(ACCOUNT_LOGIN) + " em " + AccountInfoString(ACCOUNT_SERVER));
   if(InpConta) ExportarConta();
   ArrayResize(gTarSym, 0); ArrayResize(gTarTf, 0);
   if(!InpPrecos) return;
   ExportarSimbolos();
   LerEstado();
   string tempos[], ativos[];
   Lista(InpTempos, tempos);
   if(Lista(InpAtivos, ativos) == 0)
   {
      int total = SymbolsTotal(false);
      ArrayResize(ativos, total);
      for(int i = 0; i < total; i++) ativos[i] = SymbolName(i, false);
   }
   for(int t = 0; t < ArraySize(tempos); t++)
   {
      ENUM_TIMEFRAMES tf;
      if(!TempoDeTexto(tempos[t], tf)) { Log("tempo " + tempos[t] + " não aceito (use M1,M5,M15,M30,H1,H4,D1)", "AVISO"); continue; }
      for(int i = 0; i < ArraySize(ativos); i++) Fila(ativos[i], tempos[t]);
   }
   ENUM_TIMEFRAMES tfd;
   if(InpDetalhe != "" && TempoDeTexto(InpDetalhe, tfd))
   {
      string det[]; Lista(InpDetalheAtivos, det);
      if(InpOperadosDias > 0) for(int i = 0; i < ArraySize(gOperados); i++) Juntar(det, gOperados[i]);
      for(int i = 0; i < ArraySize(det); i++) Fila(det[i], InpDetalhe);
   }
   Log("velas: " + (string)ArraySize(gTarSym) + " séries na fila");
}

void Fila(string sym, string tf)
{
   int k = ArraySize(gTarSym); ArrayResize(gTarSym, k + 1); ArrayResize(gTarTf, k + 1);
   gTarSym[k] = sym; gTarTf[k] = tf;
}

void Passo()
{
   int fim = MathMin(gProx + InpLote, ArraySize(gTarSym));
   for(; gProx < fim; gProx++)
   {
      int v = BaixarSerie(gTarSym[gProx], gTarTf[gProx]);
      if(v > 0) gVelas += v;
   }
   if(gProx >= ArraySize(gTarSym)) Finalizar();
}

void Finalizar()
{
   if(InpPrecos) GravarEstado();
   for(int i = 0; i < ArraySize(gLigados); i++) SymbolSelect(gLigados[i], false);  // devolve a Observação do Mercado como estava
   ArrayResize(gLigados, 0);
   int seg = (int)(TimeLocal() - gInicio);
   string av = gUltAvisos; StringReplace(av, "\\", "/"); StringReplace(av, "\"", "'");
   string js = "{\n \"versao\": \"" + VERSAO + "\",\n \"origem\": \"ExportadorMesa.mq5\",\n \"fim\": \"" + TimeToString(TimeLocal(), TIME_DATE | TIME_SECONDS) +
               "\",\n \"segundos\": " + (string)seg + ",\n \"conta\": " + (string)AccountInfoInteger(ACCOUNT_LOGIN) + ",\n \"servidor\": \"" +
               AccountInfoString(ACCOUNT_SERVER) + "\",\n \"series\": " + (string)ArraySize(gTarSym) + ",\n \"velas_novas\": " + (string)gVelas +
               ",\n \"series_pendentes\": " + (string)gPendentes + ",\n \"avisos\": " + (string)gAvisos + ",\n \"erros\": " + (string)gErros +
               ",\n \"ultimos_avisos\": \"" + av + "\"\n}\n";
   GravarTudo(PASTA + "\\ultima_exportacao.json", js);
   Log("fim em " + (string)seg + " s: " + (string)gVelas + " velas novas, " + (string)gPendentes + " séries ainda carregando (vão na próxima), " +
       (string)gAvisos + " avisos, " + (string)gErros + " erros");
   gRodando = false;
   gProxima = TimeLocal() + InpHoras * 3600;
   Comment("ExportadorMesa " + VERSAO + ": última exportação " + TimeToString(TimeLocal(), TIME_DATE | TIME_MINUTES) +
           ", próxima " + TimeToString(gProxima, TIME_DATE | TIME_MINUTES));
}

int OnInit()
{
   if(InpHoras < 1 || InpLote < 1 || InpMaxVelas < 100) { Print("ExportadorMesa: parâmetros inválidos."); return(INIT_PARAMETERS_INCORRECT); }
   CriarPastas(PASTA);
   gProxima = TimeLocal() + 10;   // primeira exportação 10 s depois de ligar
   EventSetTimer(2);
   Comment("ExportadorMesa " + VERSAO + ": primeira exportação em instantes (só lê dados, não opera)");
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(gRodando && InpPrecos) GravarEstado();   // guarda o que já foi feito; o resto vai na próxima
   Comment("");
}

void OnTimer()
{
   if(!gRodando)
   {
      if(TimeLocal() < gProxima) return;
      if(!TerminalInfoInteger(TERMINAL_CONNECTED)) { gProxima = TimeLocal() + 300; return; }   // sem conexão: tenta em 5 min
      Iniciar();
      if(ArraySize(gTarSym) == 0) { Finalizar(); return; }
      return;
   }
   Passo();
}

void OnTick() {}
//+------------------------------------------------------------------+
