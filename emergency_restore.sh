#!/bin/bash
# emergency_restore.sh

BACKUP_DIR="/yedekler"
RESTORE_PATH="/"

echo "🚨 Acil Geri Yükleme Başlatılıyor..."

# En son yedeği bul
LATEST_BACKUP=$(ls -t $BACKUP_DIR/*.tbp | head -1)

if [ -z "$LATEST_BACKUP" ]; then
    echo "❌ Yedek bulunamadı!"
    exit 1
fi

echo "📦 En son yedek: $LATEST_BACKUP"

# Geri yükle
sudo python app.py --restore "$LATEST_BACKUP" --restore-path "$RESTORE_PATH"

if [ $? -eq 0 ]; then
    echo "✅ Geri yükleme başarılı!"
else
    echo "❌ Geri yükleme başarısız!"
fi