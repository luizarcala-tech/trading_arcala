#!/bin/bash
# Atualização diária da Mesa v1.00: recebe a pasta com os arquivos do consolidar.sh baixados do Drive
# (mesa_d1_todos, mesa_d1_principais, mesa_h4_1 e mesa_m5, todos .csv.gz) e refaz os dados de data/.
# Uso, na raiz do repositório: tools/atualizar_diario.sh PASTA
set -eu
P=${1:?uso: tools/atualizar_diario.sh PASTA}
EXTRA=/mnt/project-files/robos/dados/d1_extra
D1=()
[ -d "$EXTRA" ] && D1+=("$EXTRA")
for f in mesa_d1_todos mesa_d1_principais; do [ -f "$P/$f.csv.gz" ] && D1+=("$P/$f.csv.gz"); done
python3 tools/radar.py "${D1[@]}"
python3 tools/montar_laboratorio.py "$P/mesa_h4_1.csv.gz"
# O M5 só entra quando os guias da Mesa também estão no arquivo; sem eles, as colunas ficariam vazias.
if [ -f "$P/mesa_m5.csv.gz" ]; then
  ATIVOS=$(gzip -dc "$P/mesa_m5.csv.gz" | cut -f1 | sort -u)
  FALTA=""
  for g in USDJPY XAGUSD NAS100; do grep -q "^$g" <<<"$ATIVOS" || FALTA="$FALTA $g"; done
  if [ -z "$FALTA" ]; then python3 tools/montar_dados.py "$P/mesa_m5.csv.gz" --atualizar
  else echo "mercado.json não mudou: faltam no M5:$FALTA"; fi
fi
