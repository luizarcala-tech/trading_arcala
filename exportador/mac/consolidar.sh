#!/bin/bash
# Consolidador da Mesa no Mac (v1.02, 25/12/2026): junta os milhares de CSV de velas do ExportadorMesa em poucos
# arquivos compactados, que a atualização diária da Mesa lê do Google Drive. Só LÊ os CSV; não toca no MT5 nem na conta.
# Uso: bash consolidar.sh "<.../Common/Files/MesaTrading>" "<.../Meu Drive/MesaTrading>"
# Grava em <destino>/consolidado:
#   mesa_d1_principais.csv.gz  D1 de todo o histórico dos ativos principais
#   mesa_h4_1..4.csv.gz        H4 de todo o histórico dos principais, em 4 partes (o conector do Drive só baixa até 10 MB)
#   mesa_d1_todos_1..4.csv.gz  D1 de todos os ativos, ano atual e dois anteriores, em 4 partes pelo mesmo limite
#   mesa_m5.csv.gz             M5 do ano atual e de dezembro do anterior, dos ativos que a Mesa usa em M5
#   consolidado.txt            quando rodou e quantos ativos entraram
# Colunas (tab): ativo, data (AAAA.MM.DD), hora, abertura, máxima, mínima, fechamento, spread em pontos
set -u
ORIGEM="${1:?informe a pasta MesaTrading do MT5}/dados/barras"
SAIDA="${2:?informe a pasta MesaTrading do Drive}/consolidado"
P1="XAUUSD XAGUSD XPTUSD XPDUSD Copper SpotCrude SpotBrent NatGas USDX"
P2="US500 NAS100 US30 US2000 GER40 UK100 JPN225 HK50 AUS200 VIX USTN10YR-F TLT.US GDX.US"
P3="EURUSD GBPUSD USDJPY USDCHF USDCAD AUDUSD NZDUSD EURJPY GBPJPY AUDJPY EURGBP USDCNH USDMXN USDZAR USDBRL USDSEK USDNOK"
P4="BTCUSD ETHUSD SOLUSD Coffee Sugar Cocoa Cotton Soybeans Corn Wheat"
PRINCIPAIS="$P1 $P2 $P3 $P4"
M5="XAUUSD USDJPY XAGUSD NAS100 EURUSD"
[ -d "$ORIGEM" ] || { echo "Não achei $ORIGEM"; exit 1; }
mkdir -p "$SAIDA" || exit 1
TMP=$(mktemp -d) || exit 1
trap 'rm -rf "$TMP"' EXIT
ANO=$(date +%Y)

# lê da entrada a lista de arquivos e escreve as velas, sem cabeçalho e com o ativo na frente
juntar() {
  while IFS= read -r f; do
    b=$(basename "$f" .csv)
    awk -F'\t' -v OFS='\t' -v a="${b%_*_*}" '{sub(/\r$/,"")} /^[0-9]/{print a,$1,$2,$3,$4,$5,$6,$9}' "$f"
  done
}
# grava comprimido e só troca o arquivo do Drive no fim
gravar() {
  n=$(cut -f1 "$TMP/x" | sort -u | wc -l | tr -d ' ')
  [ "$n" -gt 0 ] && gzip -9 -c "$TMP/x" > "$TMP/x.gz" && cat "$TMP/x.gz" > "$SAIDA/$1"
  echo "$1: $n ativos, $(wc -l < "$TMP/x" | tr -d ' ') velas" | tee -a "$TMP/resumo"
}
por_ativo() { for a in $2; do for f in "$ORIGEM/$1"/*/"${a}_$1_"[0-9]*.csv; do [ -f "$f" ] && echo "$f"; done; done; }

date '+%Y-%m-%d %H:%M:%S consolidar v1.02' > "$TMP/resumo"
por_ativo D1 "$PRINCIPAIS" | juntar > "$TMP/x"; gravar mesa_d1_principais.csv.gz
i=0; for g in "$P1" "$P2" "$P3" "$P4"; do i=$((i+1)); por_ativo H4 "$g" | juntar > "$TMP/x"; gravar mesa_h4_$i.csv.gz; done
for a in $((ANO-2)) $((ANO-1)) $ANO; do find "$ORIGEM/D1/$a" -type f -name '*.csv' 2>/dev/null; done | juntar > "$TMP/todos"
# cada ativo vai inteiro para uma das 4 partes
awk -F'\t' -v d="$TMP/parte" '{if(!($1 in p)) p[$1]=(n++)%4+1; print > (d p[$1])}' "$TMP/todos"
for i in 1 2 3 4; do touch "$TMP/parte$i"; mv "$TMP/parte$i" "$TMP/x"; gravar mesa_d1_todos_$i.csv.gz; done
# dezembro do ano anterior entra junto para a virada do ano não deixar buraco na Mesa
for a in $M5; do for y in $((ANO-1)) $ANO; do f="$ORIGEM/M5/$y/${a}_M5_$y.csv"; [ -f "$f" ] && echo "$f"; done; done | juntar |
  awk -F'\t' -v y="$ANO" 'substr($2,1,4)==y || substr($2,6,2)=="12"' > "$TMP/x"; gravar mesa_m5.csv.gz
cat "$TMP/resumo" > "$SAIDA/consolidado.txt"
