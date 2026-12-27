"""Copia os robôs, presets e manuais do repositório para a pasta de download do projeto,
com o número da versão no nome de cada arquivo (pedido do dono, 16/12/2026).

A versão sai do `#property version` de cada .mq5. Exemplos do que é gerado:
  robos/BlueDragon_v0.10.mq5
  robos/presets/BlueDragon_v0.10_Padrao.set
  robos/presets/LEIAME_RedDragonPT_v1.13.md
  robos/versoes/RedDragonPT_v1.13.mq5   (arquivo de todas as versões; nunca é apagado)
Arquivos antigos de versões anteriores saem de robos/ e robos/presets/ (ficam só em robos/versoes/).

Uso: python3 tools/publicar_robos.py [PASTA]   (padrão /mnt/project-files/robos)
"""
import os, re, shutil, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = sys.argv[1] if len(sys.argv) > 1 else '/mnt/project-files/robos'
ROBOS = ['BlueDragon', 'BlueDragonIndicador', 'BlueEagle', 'BlueHawk', 'RedDragonPT', 'GradeProtegida', 'OuroFaixa']
# manual/histórico de cada robô: arquivo no repo -> prefixo no download
DOCS = {'RedDragonPT': {'presets/LEIAME.md': 'LEIAME_RedDragonPT', 'presets/VERSOES.md': 'VERSOES_RedDragonPT'},
        'BlueDragon': {'presets/VERSOES_BlueDragon.md': 'VERSOES_BlueDragon'},
        'BlueEagle': {'presets/VERSOES_BlueEagle.md': 'VERSOES_BlueEagle'},
        'BlueHawk': {'presets/VERSOES_BlueHawk.md': 'VERSOES_BlueHawk'}}


def versao(robo):
    txt = open(os.path.join(RAIZ, robo + '.mq5'), encoding='utf-8').read()
    return re.search(r'#property\s+version\s+"([^"]+)"', txt).group(1)


def main():
    pre = os.path.join(DEST, 'presets'); arq = os.path.join(DEST, 'versoes')
    for p in (DEST, pre, arq):
        os.makedirs(p, exist_ok=True)
    feitos = []
    for robo in ROBOS:
        v = 'v' + versao(robo)
        # tira cópias antigas (sem versão ou de outra versão) da pasta principal e de presets
        for pasta in (DEST, pre):
            for f in os.listdir(pasta):
                caminho = os.path.join(pasta, f)
                if not os.path.isfile(caminho):
                    continue
                donos = [robo] + list(DOCS.get(robo, {}).values())
                if any(f == d + os.path.splitext(f)[1] or f.startswith(d + '_') for d in donos) and v not in f:
                    os.remove(caminho)
        for src in DOCS.get(robo, {}):   # nomes antigos, sem versão (LEIAME.md, VERSOES.md)
            antigo = os.path.join(pre, os.path.basename(src))
            if os.path.isfile(antigo):
                os.remove(antigo)
        alvo = os.path.join(DEST, f'{robo}_{v}.mq5')
        shutil.copy(os.path.join(RAIZ, robo + '.mq5'), alvo); feitos.append(alvo)
        copia = os.path.join(arq, f'{robo}_{v}.mq5')
        if not os.path.exists(copia):
            shutil.copy(os.path.join(RAIZ, robo + '.mq5'), copia); feitos.append(copia)
        for f in sorted(os.listdir(os.path.join(RAIZ, 'presets'))):
            if f.startswith(robo + '_') and f.endswith('.set'):
                nome = f'{robo}_{v}_{f[len(robo) + 1:]}'
                shutil.copy(os.path.join(RAIZ, 'presets', f), os.path.join(pre, nome)); feitos.append(nome)
        for src, prefixo in DOCS.get(robo, {}).items():
            nome = f'{prefixo}_{v}.md'
            shutil.copy(os.path.join(RAIZ, src), os.path.join(pre, nome)); feitos.append(nome)
    print('\n'.join(feitos))


if __name__ == '__main__':
    main()
