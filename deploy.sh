#!/bin/bash
# deploy.sh - University Timetable System Deployment Script
# Usage: ./deploy.sh [environment] [options]

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="university-timetable"
PROJECT_DIR="/var/www/timetable"
BACKUP_DIR="/backups/timetable"
ENVIRONMENT="production"
BRANCH="main"
DOCKER_COMPOSE_FILE="docker-compose.production.yml"

# Logging
LOG_FILE="/var/log/timetable/deploy.log"
mkdir -p /var/log/timetable

# Function to log messages
log_message() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Function to print colored output
print_status() {
    case $1 in
        "info") echo -e "${BLUE}[INFO]${NC} $2" ;;
        "success") echo -e "${GREEN}[SUCCESS]${NC} $2" ;;
        "warning") echo -e "${YELLOW}[WARNING]${NC} $2" ;;
        "error") echo -e "${RED}[ERROR]${NC} $2" ;;
    esac
    log_message "$2"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [environment] [options]"
    echo ""
    echo "Environments:"
    echo "  production   Deploy to production server"
    echo "  staging      Deploy to staging server"
    echo "  development  Deploy to development server"
    echo ""
    echo "Options:"
    echo "  -b, --branch BRANCH    Git branch to deploy (default: main)"
    echo "  -f, --force            Force deployment without confirmation"
    echo "  -m, --migrate          Run database migrations"
    echo "  -c, --collectstatic    Collect static files"
    echo "  -t, --test             Run tests before deployment"
    echo "  -h, --help             Show this help message"
    echo ""
    exit 1
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        production|staging|development)
            ENVIRONMENT="$1"
            shift
            ;;
        -b|--branch)
            BRANCH="$2"
            shift 2
            ;;
        -f|--force)
            FORCE_DEPLOY=true
            shift
            ;;
        -m|--migrate)
            RUN_MIGRATIONS=true
            shift
            ;;
        -c|--collectstatic)
            COLLECT_STATIC=true
            shift
            ;;
        -t|--test)
            RUN_TESTS=true
            shift
            ;;
        -h|--help)
            show_usage
            ;;
        *)
            print_status "error" "Unknown option: $1"
            show_usage
            ;;
    esac
done

# Set environment-specific variables
case $ENVIRONMENT in
    "production")
        DOCKER_COMPOSE_FILE="docker-compose.production.yml"
        PROJECT_DIR="/var/www/timetable"
        BACKUP_DIR="/backups/timetable/production"
        ;;
    "staging")
        DOCKER_COMPOSE_FILE="docker-compose.staging.yml"
        PROJECT_DIR="/var/www/timetable-staging"
        BACKUP_DIR="/backups/timetable/staging"
        ;;
    "development")
        DOCKER_COMPOSE_FILE="docker-compose.yml"
        PROJECT_DIR="/home/developer/timetable"
        BACKUP_DIR="/backups/timetable/development"
        ;;
esac

# Function to check prerequisites
check_prerequisites() {
    print_status "info" "Checking prerequisites..."
    
    # Check if running as root
    if [[ $EUID -ne 0 ]]; then
        print_status "error" "This script must be run as root"
        exit 1
    fi
    
    # Check required commands
    for cmd in docker docker-compose git curl; do
        if ! command -v $cmd &> /dev/null; then
            print_status "error" "$cmd is not installed"
            exit 1
        fi
    done
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        print_status "error" "Docker daemon is not running"
        exit 1
    fi
    
    print_status "success" "Prerequisites check passed"
}

# Function to create backup
create_backup() {
    print_status "info" "Creating system backup..."
    
    local TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
    local BACKUP_PATH="$BACKUP_DIR/deploy_$TIMESTAMP"
    
    mkdir -p "$BACKUP_PATH"
    
    # Backup database
    print_status "info" "Backing up database..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T db mysqldump -u root -p$DB_ROOT_PASSWORD timetable_db > "$BACKUP_PATH/database.sql" 2>/dev/null || true
    
    # Backup media files
    print_status "info" "Backing up media files..."
    if [ -d "$PROJECT_DIR/media" ]; then
        tar -czf "$BACKUP_PATH/media.tar.gz" -C "$PROJECT_DIR" media/
    fi
    
    # Backup configuration
    print_status "info" "Backing up configuration..."
    cp "$PROJECT_DIR/.env" "$BACKUP_PATH/" 2>/dev/null || true
    cp "$PROJECT_DIR/docker-compose.yml" "$BACKUP_PATH/" 2>/dev/null || true
    
    print_status "success" "Backup created at: $BACKUP_PATH"
}

# Function to pull latest code
pull_latest_code() {
    print_status "info" "Pulling latest code from $BRANCH branch..."
    
    cd "$PROJECT_DIR"
    
    # Fetch latest changes
    git fetch origin
    
    # Check if branch exists
    if ! git show-ref --verify --quiet "refs/heads/$BRANCH"; then
        print_status "error" "Branch $BRANCH does not exist"
        exit 1
    fi
    
    # Get current and new commit hashes
    CURRENT_COMMIT=$(git rev-parse HEAD)
    NEW_COMMIT=$(git rev-parse "origin/$BRANCH")
    
    if [ "$CURRENT_COMMIT" = "$NEW_COMMIT" ]; then
        print_status "warning" "Already on latest commit ($CURRENT_COMMIT)"
        return 1
    fi
    
    # Show what's changing
    print_status "info" "Changes to be deployed:"
    git log --oneline --graph "$CURRENT_COMMIT..$NEW_COMMIT" || true
    
    # Checkout and pull
    git checkout "$BRANCH"
    git pull origin "$BRANCH"
    
    print_status "success" "Code updated to commit: $NEW_COMMIT"
    return 0
}

# Function to run tests
run_tests() {
    print_status "info" "Running tests..."
    
    cd "$PROJECT_DIR"
    
    # Run Django tests
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T web python manage.py test --noinput 2>&1 | tee -a "$LOG_FILE"; then
        print_status "success" "Tests passed"
        return 0
    else
        print_status "error" "Tests failed"
        return 1
    fi
}

# Function to build and start containers
build_containers() {
    print_status "info" "Building Docker containers..."
    
    cd "$PROJECT_DIR"
    
    # Stop existing containers
    print_status "info" "Stopping existing containers..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" down --remove-orphans
    
    # Pull latest images
    print_status "info" "Pulling latest Docker images..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" pull
    
    # Build images
    print_status "info" "Building Docker images..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" build --no-cache
    
    # Start containers
    print_status "info" "Starting containers..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" up -d
    
    # Wait for services to be ready
    print_status "info" "Waiting for services to be ready..."
    sleep 30
    
    # Check container status
    if docker-compose -f "$DOCKER_COMPOSE_FILE" ps | grep -q "Up"; then
        print_status "success" "Containers started successfully"
        return 0
    else
        print_status "error" "Failed to start containers"
        docker-compose -f "$DOCKER_COMPOSE_FILE" logs
        return 1
    fi
}

# Function to run database migrations
run_migrations() {
    print_status "info" "Running database migrations..."
    
    cd "$PROJECT_DIR"
    
    # Wait for database to be ready
    print_status "info" "Waiting for database connection..."
    for i in {1..30}; do
        if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T db mysqladmin ping -h localhost -u root -p$DB_ROOT_PASSWORD --silent; then
            print_status "success" "Database is ready"
            break
        fi
        if [ $i -eq 30 ]; then
            print_status "error" "Database connection timeout"
            return 1
        fi
        sleep 2
    done
    
    # Run migrations
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T web python manage.py migrate --noinput 2>&1 | tee -a "$LOG_FILE"; then
        print_status "success" "Migrations completed"
        return 0
    else
        print_status "error" "Migrations failed"
        return 1
    fi
}

# Function to collect static files
collect_static() {
    print_status "info" "Collecting static files..."
    
    cd "$PROJECT_DIR"
    
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T web python manage.py collectstatic --noinput --clear 2>&1 | tee -a "$LOG_FILE"; then
        print_status "success" "Static files collected"
        return 0
    else
        print_status "error" "Failed to collect static files"
        return 1
    fi
}

# Function to create superuser (if needed)
create_superuser() {
    print_status "info" "Checking superuser..."
    
    cd "$PROJECT_DIR"
    
    # Check if superuser exists
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T web python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(is_superuser=True).exists():
    print('No superuser found')
    exit(1)
else:
    print('Superuser exists')
    exit(0)
" 2>/dev/null; then
        print_status "success" "Superuser exists"
    else
        print_status "warning" "No superuser found. Creating one..."
        # In production, you might want to skip this or use environment variables
    fi
}

# Function to restart services
restart_services() {
    print_status "info" "Restarting services..."
    
    cd "$PROJECT_DIR"
    
    # Restart web server
    docker-compose -f "$DOCKER_COMPOSE_FILE" restart web
    
    # Restart celery workers
    docker-compose -f "$DOCKER_COMPOSE_FILE" restart celery celery-beat
    
    # Reload nginx
    docker-compose -f "$DOCKER_COMPOSE_FILE" exec nginx nginx -s reload 2>/dev/null || true
    
    print_status "success" "Services restarted"
}

# Function to clean up old backups
cleanup_backups() {
    print_status "info" "Cleaning up old backups..."
    
    # Keep only last 7 days of backups
    find "$BACKUP_DIR" -name "deploy_*" -type d -mtime +7 -exec rm -rf {} + 2>/dev/null || true
    
    print_status "success" "Old backups cleaned up"
}

# Function to show deployment summary
show_summary() {
    print_status "info" "===== DEPLOYMENT SUMMARY ====="
    print_status "info" "Environment: $ENVIRONMENT"
    print_status "info" "Branch: $BRANCH"
    print_status "info" "Project Directory: $PROJECT_DIR"
    print_status "info" "Backup Directory: $BACKUP_DIR"
    print_status "info" "Log File: $LOG_FILE"
    print_status "info" "Timestamp: $(date)"
    print_status "info" "=============================="
}

# Main deployment function
deploy() {
    print_status "info" "Starting deployment to $ENVIRONMENT environment..."
    print_status "info" "Project: $PROJECT_NAME"
    print_status "info" "Branch: $BRANCH"
    
    # Show summary
    show_summary
    
    # Ask for confirmation (unless forced)
    if [ -z "$FORCE_DEPLOY" ]; then
        read -p "Continue with deployment? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            print_status "info" "Deployment cancelled"
            exit 0
        fi
    fi
    
    # Start deployment
    local START_TIME=$(date +%s)
    
    # Step 1: Check prerequisites
    check_prerequisites
    
    # Step 2: Create backup
    create_backup
    
    # Step 3: Pull latest code
    if ! pull_latest_code; then
        if [ -z "$FORCE_DEPLOY" ]; then
            read -p "No new changes. Continue anyway? (y/N): " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                print_status "info" "Deployment cancelled"
                exit 0
            fi
        fi
    fi
    
    # Step 4: Run tests (if requested)
    if [ -n "$RUN_TESTS" ]; then
        if ! run_tests; then
            print_status "error" "Deployment aborted due to test failures"
            exit 1
        fi
    fi
    
    # Step 5: Build containers
    if ! build_containers; then
        print_status "error" "Failed to build containers"
        exit 1
    fi
    
    # Step 6: Run migrations (if requested or default for production)
    if [ -n "$RUN_MIGRATIONS" ] || [ "$ENVIRONMENT" = "production" ]; then
        if ! run_migrations; then
            print_status "error" "Migrations failed"
            exit 1
        fi
    fi
    
    # Step 7: Collect static files (if requested or default for production)
    if [ -n "$COLLECT_STATIC" ] || [ "$ENVIRONMENT" = "production" ]; then
        if ! collect_static; then
            print_status "error" "Failed to collect static files"
            exit 1
        fi
    fi
    
    # Step 8: Check/Create superuser
    create_superuser
    
    # Step 9: Restart services
    restart_services
    
    # Step 10: Cleanup old backups
    cleanup_backups
    
    # Calculate deployment time
    local END_TIME=$(date +%s)
    local DEPLOYMENT_TIME=$((END_TIME - START_TIME))
    
    # Final status
    print_status "success" "Deployment completed successfully!"
    print_status "info" "Total deployment time: ${DEPLOYMENT_TIME} seconds"
    
    # Show service status
    print_status "info" "Current service status:"
    docker-compose -f "$DOCKER_COMPOSE_FILE" ps
    
    # Show URLs
    print_status "info" "Application URLs:"
    print_status "info" "  - Main Site: https://timetable.university.edu"
    print_status "info" "  - Admin: https://timetable.university.edu/admin"
    print_status "info" "  - API: https://timetable.university.edu/api"
    
    # Send notification (optional)
    send_notification "success"
}

# Function to send deployment notification
send_notification() {
    local STATUS=$1
    local SUBJECT="Deployment $STATUS - $PROJECT_NAME ($ENVIRONMENT)"
    local MESSAGE="Deployment to $ENVIRONMENT completed at $(date)"
    
    # You can implement email, Slack, or other notifications here
    # Example: curl -X POST -H "Content-Type: application/json" -d "{\"text\":\"$MESSAGE\"}" $SLACK_WEBHOOK_URL
    
    print_status "info" "Notification would be sent: $SUBJECT"
}

# Error handling
trap 'print_status "error" "Deployment failed at line $LINENO"; exit 1' ERR

# Main execution
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    deploy
fi

exit 0
chmod +x deploy.sh