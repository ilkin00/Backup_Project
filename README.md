🔄 Backup Operations
# Basic backup
sudo python app.py --source /home --target /backups

# Backup system configurations
sudo python app.py --source /etc --target /backups --workers 1 --memory 1

# Backup with custom name
sudo python app.py --source /home --name "daily_backup" --workers 2 --memory 2

# Low memory usage
sudo python app.py --source /home --memory 1 --workers 1

📥 Restore Operations
# List available backups
sudo python app.py --target /backups --list

# Full system restore
sudo python app.py --restore /backups/turbo_backup_20251001_021052.tbp --restore-path /

# Test restore to different directory
sudo python app.py --restore /backups/turbo_backup_20251001_021052.tbp --restore-path /tmp/test-restore

# Fast restore (without hash verification)
sudo python app.py --restore /backups/turbo_backup_20251001_021052.tbp --no-verify

⚙️ Parameter Reference
Parameter	Description	Default
--source	Source directory to backup	/home
--target	Backup storage directory	/backups
--workers	Number of worker threads	2
--memory	Maximum memory usage (GB)	2
--name	Custom backup filename	auto-generated
--restore	Backup file to restore	-
--restore-path	Restore target path	/
--list	List available backups	False
--no-verify	Skip hash verification	False

#!/bin/bash
# daily_backup.sh

cd /path/to/backup-script
source env/bin/activate

sudo python app.py \
    --source /home \
    --target /backups \
    --name "daily_$(date +%Y%m%d)" \
    --workers 2 \
    --memory 2

📊 Performance Statistics

Sample Output:
text

📊 BACKUP STATISTICS
==================================================
⏱️  Total Time: 2.95 seconds (0.05 minutes)
📁 Total Files: 452
✅ Processed Files: 452
💾 Total Size: 0.01 GB
🗜️  Compressed: 0.00 GB
📈 Compression Ratio: 70.6%
🚀 Processing Speed: 1.83 MB/s
