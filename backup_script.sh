#!/bin/bash
# backup_script.sh - University Timetable System Backup Script
# Run daily via cron: 0 2 * * * /path/to/backup_script.sh

set -e

# Configuration
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DATE=$(date +"%Y-%m-%d")

# Directories
BASE_BACKUP_DIR="/backups/timetable"
DAILY_BACKUP_DIR="$BASE_BACKUP_DIR/daily"
WEEKLY_BACKUP_DIR="$BASE_BACKUP_DIR/weekly"
MONTHLY_BACKUP_DIR="$BASE_BACKUP_DIR/monthly"
APP_DIR="/var/www/timetable"
LOG_DIR="/var/log/timetable"

# Database
DB_NAME="timetable_prod"
DB_USER="timetable_prod"
DB_HOST="localhost"
DB_PORT="3306"

# Email
EMAIL_RECIPIENT="sysadmin@university.edu"
EMAIL_SUBJECT="Timetable System Backup Report - $DATE"

# Logging
LOG_FILE="$LOG_DIR/backup_$TIMESTAMP.log"

# Retention (days)
DAILY_RETENTION=7
WEEKLY_RETENTION=30
MONTHLY_RETENTION=365

# Functions
init_logging() {
    mkdir -p "$LOG_DIR"
    echo "==========================================" | tee -a "$LOG_FILE"
    echo "University Timetable System Backup" | tee -a "$LOG_FILE"
    echo "Started: $(date '+%Y-%m-%d %H:%M:%S')" | tee -a "$LOG_FILE"
    echo "==========================================" | tee -a "$LOG_FILE"
}

log_message() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

ensure_directory() {
    if [ ! -d "$1" ]; then
        mkdir -p "$1"
        log_message "Created directory: $1"
    fi
}

check_success() {
    if [ $? -eq 0 ]; then
        log_message "SUCCESS: $1"
        return 0
    else
        log_message "ERROR: $1 failed"
        return 1
    fi
}

# Create directories
ensure_directory "$DAILY_BACKUP_DIR"
ensure_directory "$WEEKLY_BACKUP_DIR"
ensure_directory "$MONTHLY_BACKUP_DIR"

# Start logging
init_logging

# Determine backup type (daily, weekly, or monthly)
DAY_OF_WEEK=$(date +%u)  # 1=Monday, 7=Sunday
DAY_OF_MONTH=$(date +%d)

if [ "$DAY_OF_MONTH" = "01" ]; then
    BACKUP_TYPE="monthly"
    BACKUP_DIR="$MONTHLY_BACKUP_DIR"
    RETENTION_DAYS=$MONTHLY_RETENTION
elif [ "$DAY_OF_WEEK" = "7" ]; then  # Sunday
    BACKUP_TYPE="weekly"
    BACKUP_DIR="$WEEKLY_BACKUP_DIR"
    RETENTION_DAYS=$WEEKLY_RETENTION
else
    BACKUP_TYPE="daily"
    BACKUP_DIR="$DAILY_BACKUP_DIR"
    RETENTION_DAYS=$DAILY_RETENTION
fi

log_message "Starting $BACKUP_TYPE backup to: $BACKUP_DIR"

# Get database password from .env
if [ -f "$APP_DIR/.env.production" ]; then
    DB_PASSWORD=$(grep -oP 'DB_PASSWORD=\K[^"]+' "$APP_DIR/.env.production" 2>/dev/null || echo "")
else
    log_message "ERROR: .env.production not found"
    exit 1
fi

if [ -z "$DB_PASSWORD" ]; then
    log_message "ERROR: Database password not found"
    exit 1
fi

# 1. Backup Database
log_message "Backing up database: $DB_NAME"
DB_BACKUP_FILE="$BACKUP_DIR/db_backup_$TIMESTAMP.sql.gz"
mysqldump --single-transaction --quick --lock-tables=false \
    -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASSWORD" \
    "$DB_NAME" | gzip > "$DB_BACKUP_FILE"
check_success "Database backup created: $(du -h "$DB_BACKUP_FILE" | cut -f1)"

# 2. Backup Media Files
log_message "Backing up media files"
MEDIA_BACKUP_FILE="$BACKUP_DIR/media_backup_$TIMESTAMP.tar.gz"
if [ -d "$APP_DIR/media" ]; then
    tar -czf "$MEDIA_BACKUP_FILE" -C "$APP_DIR" media/
    check_success "Media backup created: $(du -h "$MEDIA_BACKUP_FILE" | cut -f1)"
else
    log_message "WARNING: Media directory not found: $APP_DIR/media"
fi

# 3. Backup Static Files
log_message "Backing up static files"
STATIC_BACKUP_FILE="$BACKUP_DIR/static_backup_$TIMESTAMP.tar.gz"
if [ -d "$APP_DIR/static" ]; then
    tar -czf "$STATIC_BACKUP_FILE" -C "$APP_DIR" static/
    check_success "Static files backup created: $(du -h "$STATIC_BACKUP_FILE" | cut -f1)"
else
    log_message "WARNING: Static directory not found: $APP_DIR/static"
fi

# 4. Backup Application Code
log_message "Backing up application code"
CODE_BACKUP_FILE="$BACKUP_DIR/code_backup_$TIMESTAMP.tar.gz"
if [ -d "$APP_DIR" ]; then
    tar -czf "$CODE_BACKUP_FILE" \
        --exclude="venv" \
        --exclude="__pycache__" \
        --exclude="*.pyc" \
        --exclude="*.pyo" \
        --exclude=".git" \
        --exclude="media" \
        --exclude="static" \
        -C "$(dirname "$APP_DIR")" "$(basename "$APP_DIR")"
    check_success "Code backup created: $(du -h "$CODE_BACKUP_FILE" | cut -f1)"
fi

# 5. Backup Configuration Files
log_message "Backing up configuration files"
CONFIG_BACKUP_FILE="$BACKUP_DIR/config_backup_$TIMESTAMP.tar.gz"
CONFIG_FILES=(
    "/etc/nginx/sites-available/timetable"
    "/etc/systemd/system/gunicorn.service"
    "/etc/systemd/system/celery.service"
    "/etc/systemd/system/celerybeat.service"
    "$APP_DIR/.env.production"
    "$APP_DIR/timetable/settings/production.py"
)

TEMP_DIR=$(mktemp -d)
for file in "${CONFIG_FILES[@]}"; do
    if [ -f "$file" ]; then
        cp --parents "$file" "$TEMP_DIR" 2>/dev/null || true
    fi
done

tar -czf "$CONFIG_BACKUP_FILE" -C "$TEMP_DIR" .
rm -rf "$TEMP_DIR"
check_success "Configuration backup created: $(du -h "$CONFIG_BACKUP_FILE" | cut -f1)"

# 6. Backup Docker Volumes (if using Docker)
if command -v docker &> /dev/null; then
    log_message "Backing up Docker volumes"
    DOCKER_BACKUP_FILE="$BACKUP_DIR/docker_volumes_$TIMESTAMP.tar.gz"
    docker run --rm -v timetable_db_data:/volume -v /tmp:/backup alpine \
        tar -czf /backup/volumes.tar.gz -C /volume ./
    mv /tmp/volumes.tar.gz "$DOCKER_BACKUP_FILE"
    check_success "Docker volumes backup created: $(du -h "$DOCKER_BACKUP_FILE" | cut -f1)"
fi

# Verify backups
log_message "Verifying backup integrity"
for backup_file in "$DB_BACKUP_FILE" "$MEDIA_BACKUP_FILE" "$STATIC_BACKUP_FILE" "$CODE_BACKUP_FILE" "$CONFIG_BACKUP_FILE"; do
    if [ -f "$backup_file" ]; then
        if gzip -t "$backup_file" 2>/dev/null || tar -tzf "$backup_file" &>/dev/null; then
            log_message "Verified: $backup_file"
        else
            log_message "ERROR: Backup corrupted: $backup_file"
        fi
    fi
done

# Calculate total backup size
TOTAL_SIZE=$(du -ch "$BACKUP_DIR"/*_backup_$TIMESTAMP.* 2>/dev/null | grep total | cut -f1)
log_message "Total backup size: $TOTAL_SIZE"

# Cleanup old backups
log_message "Cleaning up old backups (older than $RETENTION_DAYS days)"
find "$BACKUP_DIR" -type f -name "*.gz" -mtime +$RETENTION_DAYS -delete
find "$BACKUP_DIR" -type f -name "*.log" -mtime +30 -delete
find "$BACKUP_DIR" -type d -empty -delete

# Send email report
log_message "Sending email report to $EMAIL_RECIPIENT"
REPORT_FILE="/tmp/backup_report_$TIMESTAMP.txt"
{
    echo "University Timetable System - Backup Report"
    echo "=========================================="
    echo "Date: $DATE"
    echo "Backup Type: $BACKUP_TYPE"
    echo "Backup Directory: $BACKUP_DIR"
    echo ""
    echo "Backup Files Created:"
    echo "---------------------"
    ls -lh "$BACKUP_DIR"/*_backup_$TIMESTAMP.* 2>/dev/null || echo "No backup files found"
    echo ""
    echo "Total Size: $TOTAL_SIZE"
    echo ""
    echo "Backup Log:"
    echo "----------"
    tail -20 "$LOG_FILE"
} > "$REPORT_FILE"

mail -s "$EMAIL_SUBJECT" "$EMAIL_RECIPIENT" < "$REPORT_FILE"
rm -f "$REPORT_FILE"

log_message "Backup completed successfully"
echo "Backup completed. Log: $LOG_FILE"

exit 0
chmod +x backup_script.sh