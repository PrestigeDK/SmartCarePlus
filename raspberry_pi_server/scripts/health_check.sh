#!/usr/bin/env bash
set -euo pipefail

SERVICES=("postgresql" "mosquitto" "smartcare")
BACKEND_SERVICE="smartcare"
UART_DEVICE="/dev/serial0"
# Flask kører på port 443. -k fordi certifikatet er selvsigneret, og vi kalder localhost
HEALTH_URL="https://localhost/api/health"

# 1. Tjek og genstart kritiske services, hvis de er gået ned
for service in "${SERVICES[@]}"; do
    if ! systemctl is-active --quiet "$service"; then
        logger -p user.err -t smartcare-health "Fejl: $service var stoppet. Forsøger genstart..."
        systemctl restart "$service"
    fi
done

# 2. Tjek om pilleboksens serielport findes
if [ ! -e "$UART_DEVICE" ]; then
    logger -p user.crit -t smartcare-health "Fejl: Pilleboks ikke fundet på $UART_DEVICE!"
fi

# 3. Tjek om backenden svarer, og om den kan nå databasen (fanger hængende processer)
if ! curl -k -sf --max-time 5 "$HEALTH_URL" > /dev/null; then
    logger -p user.err -t smartcare-health "Fejl: Backend svarer ikke på $HEALTH_URL. Genstarter $BACKEND_SERVICE..."
    systemctl restart "$BACKEND_SERVICE"
fi
