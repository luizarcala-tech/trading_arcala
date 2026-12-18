"""Exportador diário do MetaTrader 5 para a Mesa de pesquisa (v1.00).

Roda no Windows, uma vez por dia, pelo Agendador de Tarefas (veja exportador/LEIAME.md).
Só LÊ dados do terminal: não abre, não muda e não fecha ordens. Nenhuma senha fica no código:
usa a sessão já logada no MT5 (se o terminal estiver fechado, o MT5 tenta abri-lo).

O que grava (tudo em texto, separado por tab, para o Google Drive sincronizar):
  <pasta>/dados/barras/<TEMPO>/<ANO>/<ATIVO>_<TEMPO>_<ANO>.csv  velas no formato do MT5 (Símbolos > Barras)
  <pasta>/dados/simbolos.csv                                   lista de ativos da corretora
  <pasta>/conta/negocios_<conta>.csv     todos os negócios (deals), inclusive depósitos e saques
  <pasta>/conta/posicoes_<conta>.csv     posições fechadas, uma por linha (a Mesa e o analista leem)
  <pasta>/conta/abertas_<conta>.csv      posições abertas na hora da exportação
  <pasta>/conta/conta_<conta>.csv        saldo, patrimônio e margem, uma linha por execução
  <pasta>/exportar_log.txt e ultima_exportacao.json

É incremental: cada execução só acrescenta as velas e negócios novos. A primeira demora mais
(baixa todo o histórico que a corretora entrega).

Exemplos:
  python exportar_diario.py                       (padrão: H4 e D1 de todos, M5 do XAUUSD e dos operados)
  python exportar_diario.py --listar               (só mostra quantos ativos há e o espaço estimado)
  python exportar_diario.py --pasta "G:\\Meu Drive\\MesaTrading"
  python exportar_diario.py --grupo "*USD*,XAU*"   (só esses ativos nos tempos longos)
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime, timezone

VERSAO = "1.00"

try:
    import MetaTrader5 as mt5
except ImportError:  # deixa o arquivo importável fora do Windows para os testes
    mt5 = None

SEG = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400}
CAB_BARRAS = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
INICIO_NEGOCIOS = 946684800  # 2000-01-01


# ---------------------------------------------------------------- utilidades

def tf_mt5(nome):
    return getattr(mt5, "TIMEFRAME_" + nome)


def chave(t):
    """Horário da vela (segundos, hora do servidor) -> 'AAAA.MM.DD\\tHH:MM:SS', como o export do MT5."""
    d = datetime.fromtimestamp(int(t), timezone.utc)
    return d.strftime("%Y.%m.%d\t%H:%M:%S")


def de_chave(k):
    d = datetime.strptime(k.strip()[:19], "%Y.%m.%d\t%H:%M:%S")
    return int(d.replace(tzinfo=timezone.utc).timestamp())


def limpo(nome):
    return re.sub(r'[\\/:*?"<>|\s]', "_", nome)


def texto(v):
    return str(v).replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()


def ultima_linha(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        n = f.tell()
        f.seek(max(0, n - 4096))
        linhas = [l for l in f.read().decode("utf-8", "replace").splitlines() if l.strip()]
    return linhas[-1] if linhas else ""


class Registro:
    def __init__(self, pasta):
        self.path = os.path.join(pasta, "exportar_log.txt")
        self.avisos, self.erros = [], []

    def __call__(self, msg, tipo=""):
        linha = "%s %s%s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), tipo and tipo + ": ", msg)
        print(linha, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(linha + "\n")
        if tipo == "AVISO":
            self.avisos.append(msg)
        elif tipo == "ERRO":
            self.erros.append(msg)


# ---------------------------------------------------------------- velas

class Barras:
    """Arquivos de velas por tempo, ano e ativo. Só acrescenta velas fechadas."""

    def __init__(self, pasta, log):
        self.raiz = os.path.join(pasta, "dados", "barras")
        self.log = log
        self._anos = {}

    def arquivo(self, tf, ano, sym):
        return os.path.join(self.raiz, tf, str(ano), "%s_%s_%d.csv" % (limpo(sym), tf, ano))

    def anos(self, tf):
        if tf not in self._anos:
            d = os.path.join(self.raiz, tf)
            self._anos[tf] = sorted((int(a) for a in os.listdir(d) if a.isdigit()), reverse=True) if os.path.isdir(d) else []
        return self._anos[tf]

    def ultimo(self, tf, sym):
        for ano in self.anos(tf):
            p = self.arquivo(tf, ano, sym)
            if os.path.exists(p):
                l = ultima_linha(p)
                if l and not l.startswith("<"):
                    return de_chave(l)
        return None

    def gravar(self, tf, sym, rates, digitos, depois_de):
        por_ano = {}
        for r in rates:
            t = int(r["time"])
            if depois_de is not None and t <= depois_de:
                continue
            k = chave(t)
            linha = "%s\t%.*f\t%.*f\t%.*f\t%.*f\t%d\t%d\t%d\n" % (
                k, digitos, r["open"], digitos, r["high"], digitos, r["low"], digitos, r["close"],
                int(r["tick_volume"]), int(r["real_volume"]), int(r["spread"]))
            por_ano.setdefault(int(k[:4]), []).append(linha)
        for ano, linhas in sorted(por_ano.items()):
            p = self.arquivo(tf, ano, sym)
            novo = not os.path.exists(p)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "a", encoding="utf-8", newline="") as f:
                if novo:
                    f.write(CAB_BARRAS)
                f.writelines(linhas)
            if novo and ano not in self.anos(tf):
                self._anos[tf] = sorted(self._anos[tf] + [ano], reverse=True)
        return sum(len(v) for v in por_ano.values())


def baixar_barras(B, sym, tf, maxbars, log):
    """Acrescenta as velas novas de um ativo num tempo. Devolve o número de velas gravadas."""
    info = mt5.symbol_info(sym)
    if info is None:
        log("%s: ativo não encontrado" % sym, "AVISO")
        return 0
    ultimo = B.ultimo(tf, sym)
    if ultimo is None:
        rates = mt5.copy_rates_from_pos(sym, tf_mt5(tf), 0, maxbars)
        if rates is not None and maxbars and len(rates) >= maxbars:
            log("%s %s: veio o máximo de %d velas; o histórico pode estar cortado. Em Ferramentas > Opções > "
                "Gráficos, ponha 'Máx. de barras no gráfico' em Ilimitado e apague a pasta deste ativo para baixar de novo."
                % (sym, tf, maxbars), "AVISO")
    else:
        rates = mt5.copy_rates_range(sym, tf_mt5(tf), ultimo, int(time.time()) + 3 * 86400)
    if rates is None or len(rates) == 0:
        return 0
    # Não grava a vela que ainda está se formando: ela entra completa na próxima execução.
    tick = mt5.symbol_info_tick(sym)
    if tick is not None and int(rates[-1]["time"]) + SEG[tf] > int(tick.time):
        rates = rates[:-1]
    return B.gravar(tf, sym, rates, int(info.digits), ultimo)


# ---------------------------------------------------------------- conta e operações

NEG_COLS = ["ticket", "ordem", "posicao", "horario", "tipo", "entrada", "ativo", "volume", "preco",
            "lucro", "swap", "comissao", "taxa", "magico", "comentario", "motivo", "sl", "tp"]
POS_COLS = ["Posicao", "Abertura", "Fechamento", "Ativo", "Tipo", "Volume", "Preco", "PrecoSaida",
            "SL", "TP", "Lucro", "Swap", "Comissao", "Robo", "Magico"]


def nome_tipo(t):
    return {0: "buy", 1: "sell", 2: "balance", 3: "credit"}.get(int(t), "outro_%d" % int(t))


def nome_entrada(e):
    return {0: "in", 1: "out", 2: "inout", 3: "out_by"}.get(int(e), str(e))


def ler_tab(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def escrever_tab(path, cols, linhas, modo="w"):
    novo = modo == "w" or not os.path.exists(path)
    tmp = path + ".tmp" if modo == "w" else path
    with open(tmp, modo, encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        if novo:
            w.writerow(cols)
        for l in linhas:
            w.writerow([texto(l.get(c, "")) for c in cols])
    if modo == "w":
        os.replace(tmp, path)


def exportar_negocios(pasta, login, log):
    path = os.path.join(pasta, "conta", "negocios_%s.csv" % login)
    antigos = ler_tab(path)
    vistos = {l["ticket"] for l in antigos}
    desde = INICIO_NEGOCIOS
    if antigos:
        desde = max(de_chave(l["horario"].replace(" ", "\t")) for l in antigos) - 3 * 86400
    ate = int(time.time()) + 3 * 86400
    deals = mt5.history_deals_get(desde, ate)
    if deals is None:
        log("histórico de negócios não veio (%s)" % (mt5.last_error(),), "AVISO")
        return antigos
    ordens = {o.ticket: o for o in (mt5.history_orders_get(desde, ate) or [])}
    novos = []
    for d in sorted(deals, key=lambda d: (d.time_msc, d.ticket)):
        if str(d.ticket) in vistos:
            continue
        o = ordens.get(d.order)
        novos.append(dict(ticket=d.ticket, ordem=d.order, posicao=d.position_id,
                          horario=chave(d.time).replace("\t", " "), tipo=nome_tipo(d.type),
                          entrada=nome_entrada(d.entry), ativo=d.symbol, volume=d.volume, preco=d.price,
                          lucro=d.profit, swap=d.swap, comissao=d.commission, taxa=getattr(d, "fee", 0.0),
                          magico=d.magic, comentario=d.comment, motivo=d.reason,
                          sl=getattr(o, "sl", "") if o else "", tp=getattr(o, "tp", "") if o else ""))
    if novos:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        escrever_tab(path, NEG_COLS, novos, modo="a")
    log("negócios: %d novos (%d no total)" % (len(novos), len(antigos) + len(novos)))
    return antigos + [{k: texto(v) for k, v in n.items()} for n in novos]


def f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def montar_posicoes(negocios):
    """Junta entradas e saídas pelo número da posição. Só posições já fechadas."""
    grupos = {}
    for n in negocios:
        if n["tipo"] in ("buy", "sell") and n["posicao"] not in ("", "0"):
            grupos.setdefault(n["posicao"], []).append(n)
    out = []
    for pid, ds in grupos.items():
        ent = [d for d in ds if d["entrada"] == "in"]
        sai = [d for d in ds if d["entrada"] in ("out", "out_by", "inout")]
        if not ent or not sai:
            continue
        v_in, v_out = sum(f(d["volume"]) for d in ent), sum(f(d["volume"]) for d in sai)
        if v_out + 1e-9 < v_in:
            continue  # ainda aberta (parcial)
        e0 = ent[0]
        com = e0["comentario"].strip()
        mg = int(f(e0["magico"]))
        robo = com or ("Magico %d" % mg if mg else "Manual (sem robô)")
        out.append(dict(Posicao=pid, Abertura=e0["horario"], Fechamento=sai[-1]["horario"], Ativo=e0["ativo"],
                        Tipo="compra" if e0["tipo"] == "buy" else "venda", Volume=round(v_in, 2),
                        Preco=sum(f(d["preco"]) * f(d["volume"]) for d in ent) / v_in,
                        PrecoSaida=sum(f(d["preco"]) * f(d["volume"]) for d in sai) / v_out,
                        SL=e0["sl"], TP=e0["tp"],
                        Lucro=round(sum(f(d["lucro"]) for d in ds), 2), Swap=round(sum(f(d["swap"]) for d in ds), 2),
                        Comissao=round(sum(f(d["comissao"]) + f(d["taxa"]) for d in ds), 2), Robo=robo, Magico=mg))
    out.sort(key=lambda p: p["Fechamento"])
    return out


def exportar_conta(pasta, conta, log):
    login = conta.login
    negocios = exportar_negocios(pasta, login, log)
    pos = montar_posicoes(negocios)
    escrever_tab(os.path.join(pasta, "conta", "posicoes_%s.csv" % login), POS_COLS, pos)
    log("posições fechadas: %d" % len(pos))

    abertas = []
    for p in mt5.positions_get() or []:
        abertas.append(dict(ticket=p.ticket, horario=chave(p.time).replace("\t", " "), ativo=p.symbol,
                            tipo="compra" if p.type == 0 else "venda", volume=p.volume, preco=p.price_open,
                            sl=p.sl, tp=p.tp, preco_atual=p.price_current, swap=p.swap, lucro=p.profit,
                            magico=p.magic, comentario=p.comment))
    escrever_tab(os.path.join(pasta, "conta", "abertas_%s.csv" % login),
                 ["ticket", "horario", "ativo", "tipo", "volume", "preco", "sl", "tp", "preco_atual",
                  "swap", "lucro", "magico", "comentario"], abertas)

    demo = conta.trade_mode == getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)
    linha = dict(data_hora=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), servidor=conta.server, moeda=conta.currency,
                 tipo="DEMO" if demo else "REAL", alavancagem=conta.leverage, saldo=conta.balance,
                 credito=conta.credit, patrimonio=conta.equity, margem=conta.margin, margem_livre=conta.margin_free,
                 nivel_margem=conta.margin_level, lucro_aberto=conta.profit, posicoes_abertas=len(abertas))
    escrever_tab(os.path.join(pasta, "conta", "conta_%s.csv" % login), list(linha), [linha], modo="a")
    log("conta %s: saldo %.2f, patrimônio %.2f, %d posições abertas" % (login, conta.balance, conta.equity, len(abertas)))
    return negocios


# ---------------------------------------------------------------- principal

def pasta_padrao():
    ti = mt5.terminal_info()
    return os.path.join(ti.commondata_path, "Files", "MesaTrading")


def estimar(n_longos, n_detalhe):
    # bytes por vela ~60; velas por ano: H4 ~1.600, D1 ~260, M5 ~75.000 (forex 24h, 5 dias)
    ano = n_longos * (1600 + 260) * 60 + n_detalhe * 75000 * 60
    return ano / 1e6


def main():
    p = argparse.ArgumentParser(description="Exporta preços, operações e conta do MT5 para a Mesa (v%s)." % VERSAO)
    p.add_argument("--pasta", default="", help=r"onde gravar (padrão: ...\MetaQuotes\Terminal\Common\Files\MesaTrading)")
    p.add_argument("--tempos", default="H4,D1", help="tempos de TODOS os ativos (padrão H4,D1)")
    p.add_argument("--grupo", default="", help='filtro de ativos para os tempos longos, ex.: "*USD*,XAU*" (padrão: todos)')
    p.add_argument("--detalhe", default="M5", help="tempo curto dos ativos operados (padrão M5; vazio desliga)")
    p.add_argument("--detalhe-ativos", default="XAUUSD", help="ativos que sempre têm o tempo curto")
    p.add_argument("--operados-dias", type=int, default=60,
                   help="também baixa o tempo curto dos ativos negociados nestes últimos dias (0 desliga)")
    p.add_argument("--terminal", default="", help=r"caminho do terminal64.exe, se houver mais de um MT5")
    p.add_argument("--sem-precos", action="store_true")
    p.add_argument("--sem-conta", action="store_true")
    p.add_argument("--listar", action="store_true", help="só mostra os ativos e o espaço estimado")
    a = p.parse_args()

    if mt5 is None:
        sys.exit("Pacote MetaTrader5 não encontrado. Rode: py -m pip install MetaTrader5 (só funciona no Windows).")
    ok = mt5.initialize(path=a.terminal) if a.terminal else mt5.initialize()
    if not ok:
        sys.exit("Não conectei ao MetaTrader 5: %s. Confira se o terminal está instalado e logado." % (mt5.last_error(),))
    try:
        conta = mt5.account_info()
        if conta is None:
            sys.exit("Terminal aberto, mas sem conta logada.")
        pasta = a.pasta or pasta_padrao()
        os.makedirs(pasta, exist_ok=True)
        log = Registro(pasta)
        inicio = time.time()
        ti = mt5.terminal_info()
        maxbars = int(getattr(ti, "maxbars", 0) or 0)

        grupo = a.grupo.strip()
        todos = list(mt5.symbols_get(group=grupo) if grupo else mt5.symbols_get())
        tempos = [t.strip().upper() for t in a.tempos.split(",") if t.strip()]
        detalhe = a.detalhe.strip().upper()
        for t in tempos + ([detalhe] if detalhe else []):
            if t not in SEG:
                sys.exit("Tempo %s não aceito. Use um de: %s" % (t, ", ".join(SEG)))

        if a.listar:
            print("%d ativos%s. Máx. de barras no gráfico: %s" % (len(todos), " no grupo " + grupo if grupo else "", maxbars))
            for s in sorted(todos, key=lambda s: s.path):
                print("  %-20s %s" % (s.name, s.path))
            print("Crescimento estimado: ~%.0f MB por ano (%d ativos em %s; 1 ativo em %s)"
                  % (estimar(len(todos), 1), len(todos), "/".join(tempos), detalhe or "-"))
            return

        log("início v%s: conta %s em %s, pasta %s" % (VERSAO, conta.login, conta.server, pasta))
        negocios = []
        if not a.sem_conta:
            try:
                negocios = exportar_conta(pasta, conta, log)
            except Exception:
                log("conta: " + traceback.format_exc().strip().splitlines()[-1], "ERRO")

        if not a.sem_precos:
            os.makedirs(os.path.join(pasta, "dados"), exist_ok=True)
            with open(os.path.join(pasta, "dados", "simbolos.csv"), "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh, delimiter="\t", lineterminator="\n")
                w.writerow(["ativo", "descricao", "caminho", "digitos", "moeda_base", "moeda_lucro", "contrato"])
                for s in sorted(todos, key=lambda s: s.name):
                    w.writerow([texto(s.name), texto(s.description), texto(s.path), s.digits,
                                s.currency_base, s.currency_profit, s.trade_contract_size])

            B = Barras(pasta, log)
            tarefas = [(s.name, t) for t in tempos for s in todos]
            if detalhe:
                det = {x.strip() for x in a.detalhe_ativos.split(",") if x.strip()}
                if a.operados_dias > 0:
                    corte = datetime.fromtimestamp(time.time() - a.operados_dias * 86400, timezone.utc).strftime("%Y.%m.%d")
                    det |= {n["ativo"] for n in negocios if n["tipo"] in ("buy", "sell") and n["horario"][:10] >= corte}
                tarefas += [(s, detalhe) for s in sorted(det)]

            total, com_erro = 0, 0
            for i, (sym, tf) in enumerate(tarefas, 1):
                info = mt5.symbol_info(sym)
                visivel = bool(info and info.visible)
                try:
                    if not visivel and not mt5.symbol_select(sym, True):
                        log("%s: não pôde ser ativado na Observação do Mercado" % sym, "AVISO")
                        continue
                    n = baixar_barras(B, sym, tf, maxbars, log)
                    total += n
                    if n:
                        print("  [%d/%d] %s %s: +%d velas" % (i, len(tarefas), sym, tf, n), flush=True)
                except Exception:
                    com_erro += 1
                    log("%s %s: %s" % (sym, tf, traceback.format_exc().strip().splitlines()[-1]), "ERRO")
                finally:
                    if not visivel:
                        mt5.symbol_select(sym, False)  # devolve a Observação do Mercado como estava
            log("velas: %d novas em %d séries (%d com erro)" % (total, len(tarefas), com_erro))

        resumo = dict(versao=VERSAO, fim=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      segundos=round(time.time() - inicio), conta=conta.login, servidor=conta.server,
                      ativos=len(todos), avisos=log.avisos[-50:], erros=log.erros[-50:])
        with open(os.path.join(pasta, "ultima_exportacao.json"), "w", encoding="utf-8") as fh:
            json.dump(resumo, fh, ensure_ascii=False, indent=1)
        log("fim em %d s (%d avisos, %d erros)" % (resumo["segundos"], len(log.avisos), len(log.erros)))
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
