#!/usr/bin/env bash
set -euo pipefail

# Indlæs miljøvariabler (AZURE_SAS_URL, BACKUP_PASSWORD, DB_NAME)
source /etc/smartcare/secrets.env

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M")
BACKUP_DIR="/var/backups/smartcare"
ARCHIVE_NAME="smartcare_backup_${TIMESTAMP}.tar.gz"
ENCRYPTED_FILE="${BACKUP_DIR}/${ARCHIVE_NAME}.enc"

mkdir -p "$BACKUP_DIR"

# 1. Dump PostgreSQL-databasen
sudo -u postgres pg_dump "$DB_NAME" > "${BACKUP_DIR}/db_${TIMESTAMP}.sql"

# 2. Pak database-dump + vigtige config-filer/certifikater sammen
tar -czf "${BACKUP_DIR}/${ARCHIVE_NAME}" \
    -C "$BACKUP_DIR" "db_${TIMESTAMP}.sql" \
    /etc/mosquitto/mosquitto.conf \
    /etc/smartcare/certs/

# 3. Krypter arkivet med AES-256
openssl enc -aes-256-cbc -salt -pbkdf2 \
    -in "${BACKUP_DIR}/${ARCHIVE_NAME}" \
    -out "$ENCRYPTED_FILE" \
    -pass pass:"$BACKUP_PASSWORD"

# 4. Upload til Azure Blob Storage via AzCopy (eller az cli)
azcopy copy "$ENCRYPTED_FILE" "${AZURE_SAS_URL}" --overwrite=true

# 5. Fjern ukrypterede midlertidige filer og gamle lokale backups (>7 dage)
rm -f "${BACKUP_DIR}/db_${TIMESTAMP}.sql" "${BACKUP_DIR}/${ARCHIVE_NAME}"
find "$BACKUP_DIR" -name "*.enc" -mtime +7 -delete

logger -t smartcare-backup "Krypteret backup gennemført og uploadet: ${ARCHIVE_NAME}.enc"