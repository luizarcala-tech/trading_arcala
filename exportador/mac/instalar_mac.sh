#!/bin/bash
# Exportador da Mesa no Mac (v1.01, 21/12/2026): copia a pasta MesaTrading do MT5 para o Google Drive a cada 15 minutos.
# O robô ExportadorMesa.mq5 (dentro do MT5) grava os arquivos; este script só COPIA para o Drive (o MT5 do Mac
# guarda a pasta escondida dentro de ~/Library, onde o Google Drive não chega sozinho).
# Uso:  bash instalar_mac.sh                 (acha as pastas sozinho)
#       bash instalar_mac.sh "/caminho/da/pasta/do/Drive"   (se houver mais de uma conta do Drive)
#       bash instalar_mac.sh --remover       (desliga a cópia automática)
set -u
ROTULO="com.mesatrading.sincronizar"
PLIST="$HOME/Library/LaunchAgents/$ROTULO.plist"
BASE="$HOME/Library/Application Support/MesaTradingSync"

if [ "${1:-}" = "--remover" ]; then
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null
  rm -f "$PLIST"; echo "Cópia automática desligada. (Os arquivos já copiados ficam no Drive.)"; exit 0
fi

# 1) pasta Common\Files do MT5 (dentro do Wine do MT5 para Mac)
COMUM=$(find "$HOME/Library/Application Support" -maxdepth 12 -type d -path "*MetaQuotes/Terminal/Common/Files" 2>/dev/null | head -1)
if [ -z "$COMUM" ]; then
  echo "Não achei a pasta Common/Files do MT5."
  echo "Abra o MT5 e ligue o ExportadorMesa num gráfico pelo menos uma vez, depois rode este script de novo."
  exit 1
fi
ORIGEM="$COMUM/MesaTrading"
mkdir -p "$ORIGEM"

# 2) pasta do Google Drive para computador
if [ -n "${1:-}" ]; then
  DRIVE="$1"
else
  DRIVE=$(ls -d "$HOME/Library/CloudStorage"/GoogleDrive-*/"Meu Drive" "$HOME/Library/CloudStorage"/GoogleDrive-*/"My Drive" 2>/dev/null | head -1)
fi
if [ -z "$DRIVE" ] || [ ! -d "$DRIVE" ]; then
  echo "Não achei a pasta do Google Drive. Instale o Google Drive para computador e entre na sua conta,"
  echo "ou rode:  bash instalar_mac.sh \"/caminho/da/pasta/Meu Drive\""
  exit 1
fi
DESTINO="$DRIVE/MesaTrading"
mkdir -p "$DESTINO" || { echo "Não consegui criar $DESTINO"; exit 1; }

# 3) script de cópia + tarefa do macOS (launchd) a cada 15 minutos e ao ligar o Mac
mkdir -p "$BASE" "$HOME/Library/LaunchAgents"
cat > "$BASE/sincronizar.sh" <<EOS
#!/bin/bash
# copia só o que mudou; nunca apaga nada no Drive; ignora arquivos temporários
rsync -a --exclude '*.tmp' "$ORIGEM/" "$DESTINO/" && echo "\$(date '+%Y-%m-%d %H:%M:%S') ok" >> "$BASE/sincronizar.log" \
  || echo "\$(date '+%Y-%m-%d %H:%M:%S') ERRO na cópia" >> "$BASE/sincronizar.log"
EOS
chmod +x "$BASE/sincronizar.sh"

cat > "$PLIST" <<EOP
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$ROTULO</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$BASE/sincronizar.sh</string></array>
  <key>StartInterval</key><integer>900</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardErrorPath</key><string>$BASE/erros.log</string>
</dict>
</plist>
EOP
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$PLIST" || { echo "O macOS não aceitou a tarefa automática (launchctl)."; exit 1; }

bash "$BASE/sincronizar.sh"
echo ""
echo "Pronto."
echo "  Origem (MT5):  $ORIGEM"
echo "  Destino (Drive): $DESTINO"
echo "  Cópia a cada 15 minutos; registro em: $BASE/sincronizar.log"
echo "  Arquivos dos robôs e da conta que achei no MT5:"
(cd "$ORIGEM" && find . -maxdepth 2 -type f -name '*.csv' | sed 's|^\./|    |')
[ -n "$(find "$ORIGEM" -maxdepth 2 -type f -name '*.csv' | head -1)" ] || echo "    NENHUM ainda. Ligue o Blue Dragon num gráfico do MT5 (ele grava o CSV ao iniciar)."
tail -1 "$BASE/sincronizar.log" 2>/dev/null
