#!/usr/bin/env bash
set -euo pipefail

SERVICES=("postgresql" "mosquitto" "smartcare-backend")
UART_DEVICE="/dev/ttyUSB0"
HEALTH_URL="https://localhost:5000/api/health"

# 1. Tjek og genstart kritiske services, hvis de er gået ned
for service in "${SERVICES[@]}"; do
    if ! systemctl is-active --quiet "$service"; then
        logger -p user.err -t smartcare-health "Fejl: $service var stoppet. Forsøger genstart..."
        systemctl restart "$service"
    fi
done

# 2. Tjek om pilleboksen er forbundet via UART
if [ ! -e "$UART_DEVICE" ]; then
    logger -p user.crit -t smartcare-health "Fejl: Pilleboks ikke fundet på $UART_DEVICE!"
fi

# 3. Tjek om Python API'et rent faktisk svarer (fanger hængende tråde i UART/MQTT)
if ! curl -k -sf --max-time 5 "$HEALTH_URL" > /dev/null; then
    logger -p user.err -t smartcare-health "Fejl: Backend API svarer ikke på $HEALTH_URL. Genstarter backend..."
    systemctl restart smartcare-backend
fi