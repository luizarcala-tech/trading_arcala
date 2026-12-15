"""
Exporta fechamentos do MetaTrader 5 para o CSV que a Mesa de pesquisa lê.

Requisitos: Windows, terminal MetaTrader 5 aberto e logado (de preferência na conta demo).
O script usa a sessão já aberta no terminal: nenhuma senha fica no código.

Exemplos:
  python exportar_mt5.py --listar
  python exportar_mt5.py --listar --filtro "*USD*"
  python exportar_mt5.py --alvo XAUUSD --guias EURUSD,USDJPY,GBPUSD,XAGUSD --tf M15 --barras 3000
"""
import argparse
import sys

import pandas as pd

try:
    import MetaTrader5 as mt5
except ImportError:
    sys.exit("Pacote MetaTrader5 não encontrado. Rode: pip install -r requirements.txt (só funciona no Windows).")

TIMEFRAMES = {
    "M1": mt5.TIMEFRAME_M1,
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}


def conectar():
    if not mt5.initialize():
        sys.exit(f"Não conectei ao MetaTrader 5: {mt5.last_error()}. "
                 "Confira se o terminal está aberto e logado.")
    conta = mt5.account_info()
    if conta is None:
        sys.exit("Terminal aberto, mas sem conta logada.")
    tipo = "DEMO" if conta.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "REAL"
    print(f"Conectado: conta {conta.login} ({tipo}) em {conta.server}")
    if tipo == "REAL":
        print("Atenção: conta REAL. Este script só lê dados, mas prefira a demo na fase de pesquisa.")


def listar(filtro):
    simbolos = mt5.symbols_get(group=filtro) if filtro else mt5.symbols_get()
    if not simbolos:
        print("Nenhum símbolo encontrado com esse filtro.")
        return
    for s in sorted(simbolos, key=lambda x: x.name):
        print(f"{s.name:<16} {s.description}")
    print(f"\n{len(simbolos)} símbolos. Use os nomes exatamente como aparecem acima.")


def baixar(simbolo, tf, barras):
    if not mt5.symbol_select(simbolo, True):
        print(f"  ! {simbolo}: não existe nesta corretora ou não pôde ser ativado. Ignorado.")
        return None
    dados = mt5.copy_rates_from_pos(simbolo, tf, 0, barras)
    if dados is None or len(dados) == 0:
        print(f"  ! {simbolo}: sem histórico ({mt5.last_error()}). Ignorado.")
        return None
    df = pd.DataFrame(dados)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    print(f"  {simbolo}: {len(df)} barras, de {df['time'].iloc[0]} a {df['time'].iloc[-1]}")
    return df.set_index("time")["close"].rename(simbolo)


def exportar_ordens(dias, saida):
    """Exporta o histórico de negócios (deals) para a aba Aprender da Mesa."""
    from datetime import datetime, timedelta
    fim = datetime.now() + timedelta(days=1)
    inicio = fim - timedelta(days=dias + 1)
    deals = mt5.history_deals_get(inicio, fim)
    if deals is None or len(deals) == 0:
        sys.exit(f"Nenhuma ordem encontrada nos últimos {dias} dias ({mt5.last_error()}).")
    tipos = {mt5.DEAL_TYPE_BUY: "buy", mt5.DEAL_TYPE_SELL: "sell"}
    entradas = {mt5.DEAL_ENTRY_IN: "in", mt5.DEAL_ENTRY_OUT: "out",
                mt5.DEAL_ENTRY_INOUT: "inout", mt5.DEAL_ENTRY_OUT_BY: "out_by"}
    linhas = []
    for d in deals:
        if d.type not in tipos:  # ignora depósitos, saques, ajustes
            continue
        linhas.append({"ticket": d.ticket, "order": d.order, "position_id": d.position_id,
                       "time": d.time, "symbol": d.symbol, "type": tipos[d.type],
                       "entry": entradas.get(d.entry, str(d.entry)), "volume": d.volume,
                       "price": d.price, "profit": d.profit, "commission": d.commission, "swap": d.swap})
    if not linhas:
        sys.exit("Só há movimentações de saldo no período; nenhuma ordem de compra ou venda.")
    df = pd.DataFrame(linhas)
    df.to_csv(saida, index=False)
    print(f"Pronto: {saida} com {len(df)} negócios de {df['position_id'].nunique()} posições.")
    print("Na Mesa, vá em Aprender > Importar minhas ordens e escolha este arquivo.")
    print("Atenção: o resultado vem na moeda da conta. Se a conta for em dólar, informe o câmbio na Mesa.")


def main():
    p = argparse.ArgumentParser(description="Exporta dados do MT5 para a Mesa de pesquisa.")
    p.add_argument("--listar", action="store_true", help="lista os símbolos disponíveis e sai")
    p.add_argument("--filtro", default="", help='filtro do --listar, ex.: "*USD*"')
    p.add_argument("--alvo", default="XAUUSD", help="ativo principal")
    p.add_argument("--guias", default="EURUSD,USDJPY,GBPUSD,XAGUSD",
                   help="ativos-guia separados por vírgula")
    p.add_argument("--tf", default="M15", choices=TIMEFRAMES.keys())
    p.add_argument("--barras", type=int, default=3000)
    p.add_argument("--saida", default="")
    p.add_argument("--ordens", action="store_true", help="exporta o histórico de ordens em vez de preços")
    p.add_argument("--dias", type=int, default=30, help="dias de histórico de ordens (com --ordens)")
    a = p.parse_args()

    conectar()
    try:
        if a.listar:
            listar(a.filtro)
            return
        if a.ordens:
            exportar_ordens(a.dias, a.saida or "ordens_mt5.csv")
            return
        simbolos = [a.alvo] + [s.strip() for s in a.guias.split(",") if s.strip() and s.strip() != a.alvo]
        series = [baixar(s, TIMEFRAMES[a.tf], a.barras) for s in simbolos]
        if series[0] is None:
            sys.exit(f"O ativo principal {a.alvo} não veio. Rode --listar e confira o nome.")
        series = [s for s in series if s is not None]
        if len(series) < 2:
            sys.exit("Nenhum ativo-guia válido. Rode --listar e confira os nomes.")
        # Mantém só os horários em que todos os ativos negociaram, para não comparar barras diferentes.
        df = pd.concat(series, axis=1, join="inner").dropna()
        if len(df) < 300:
            sys.exit(f"Só {len(df)} barras em comum entre os ativos. Aumente --barras ou troque os guias.")
        saida = a.saida or f"{a.alvo}_{a.tf}.csv"
        df.index.name = "time"
        df.to_csv(saida, float_format="%.6f")
        print(f"\nPronto: {saida} com {len(df)} barras em comum e {len(df.columns) - 1} ativos-guia.")
        print("Abra o index.html, vá em 'Testar com seus próprios dados' e escolha este arquivo.")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
