"""Junta os arquivos anuais do exportador diário num arquivo só, no formato do export do MT5.

O exportador (exportador/exportar_diario.py) grava as velas em
  MesaTrading/dados/barras/<TEMPO>/<ANO>/<ATIVO>_<TEMPO>_<ANO>.csv
para o Google Drive só reenviar o ano corrente. As ferramentas da Mesa (montar_dados.py,
motor de pesquisa) esperam um arquivo por ativo e tempo: este script monta esse arquivo.

Uso:
  python3 tools/juntar_barras.py PASTA_MesaTrading --ativos XAUUSD,EURUSD --tempo M5 --saida PASTA
  python3 tools/juntar_barras.py PASTA_MesaTrading --ativos XAUUSD --tempo H4 --desde 2016 --saida PASTA
Grava PASTA/<ATIVO>_<TEMPO>.csv (o montar_dados.py lê esse nome).
"""
import argparse, glob, os, re


def juntar(raiz, ativo, tempo, desde=0, ate=9999):
    base = os.path.join(raiz, 'dados', 'barras', tempo) if os.path.isdir(os.path.join(raiz, 'dados')) else os.path.join(raiz, tempo)
    nome = re.sub(r'[\\/:*?"<>|\s]', '_', ativo)
    arqs = sorted(glob.glob(os.path.join(base, '[0-9]' * 4, '%s_%s_*.csv' % (nome, tempo))))
    cab, linhas, ultimo = None, [], ''
    for p in arqs:
        ano = int(os.path.basename(os.path.dirname(p)))
        if not desde <= ano <= ate:
            continue
        L = open(p, encoding='utf-8-sig').read().splitlines()
        cab = cab or L[0]
        for l in L[1:]:
            k = l[:19]
            if l.strip() and k > ultimo:   # ignora repetidas e fora de ordem
                linhas.append(l)
                ultimo = k
    return cab, linhas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pasta', help='pasta MesaTrading (ou a pasta dados/barras)')
    ap.add_argument('--ativos', required=True, help='separados por vírgula')
    ap.add_argument('--tempo', default='H4')
    ap.add_argument('--desde', type=int, default=0)
    ap.add_argument('--ate', type=int, default=9999)
    ap.add_argument('--saida', required=True)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    for ativo in [x.strip() for x in a.ativos.split(',') if x.strip()]:
        cab, linhas = juntar(a.pasta, ativo, a.tempo.upper(), a.desde, a.ate)
        if not linhas:
            print('%s %s: nada encontrado' % (ativo, a.tempo))
            continue
        out = os.path.join(a.saida, '%s_%s.csv' % (ativo, a.tempo.upper()))
        with open(out, 'w', encoding='utf-8', newline='') as f:
            f.write(cab + '\n' + '\n'.join(linhas) + '\n')
        print('%s: %d velas, %s a %s' % (out, len(linhas), linhas[0][:16].replace('\t', ' '), linhas[-1][:16].replace('\t', ' ')))


if __name__ == '__main__':
    main()
