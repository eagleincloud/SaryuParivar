#!/bin/bash
#
# Setup Daily Summary Cron Job
# This script sets up a cron job to run the daily summary command every day at 11:59 PM IST
#

echo "=========================================="
echo "Setting up Daily Summary Cron Job"
echo "=========================================="

# Paths
APP_DIR="/home/ec2-user/Saryu_Pariwar_Web_App"
VENV_PATH="$APP_DIR/venv"
MANAGE_PY="$APP_DIR/manage.py"
CRON_LOG="$APP_DIR/logs/daily_summary.log"

# Create logs directory if it doesn't exist
mkdir -p "$APP_DIR/logs"

# Cron job command (runs at 11:59 PM IST = 6:29 PM UTC)
# Format: minute hour day month weekday command
CRON_JOB="29 18 * * * cd $APP_DIR && source $VENV_PATH/bin/activate && python $MANAGE_PY send_daily_summary >> $CRON_LOG 2>&1"

# Check if cron job already exists
if crontab -l 2>/dev/null | grep -q "send_daily_summary"; then
    echo "⚠️  Cron job already exists. Removing old entry..."
    crontab -l 2>/dev/null | grep -v "send_daily_summary" | crontab -
fi

# Add new cron job
(crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -

echo "✅ Cron job added successfully!"
echo ""
echo "📅 Schedule: Daily at 11:59 PM IST (6:29 PM UTC)"
echo "📝 Log file: $CRON_LOG"
echo ""
echo "Current crontab:"
crontab -l
echo ""
echo "=========================================="
echo "✅ Daily Summary Cron Job Setup Complete!"
echo "=========================================="

