#!/bin/bash
#
# Fix Permissions Script for Saryu Parivar Website
# Ensures all files and directories have correct permissions for Gunicorn
#

echo "=========================================="
echo "Fixing Permissions for Saryu Parivar Website"
echo "=========================================="

APP_DIR="/home/ec2-user/Saryu_Pariwar_Web_App"
cd "$APP_DIR" || exit 1

# Set ownership (ec2-user:ec2-user)
echo "📁 Setting ownership to ec2-user:ec2-user..."
sudo chown -R ec2-user:ec2-user "$APP_DIR"

# Fix directory permissions (755 - readable/executable by all, writable by owner)
echo "📂 Fixing directory permissions (755)..."
find "$APP_DIR" -type d -exec chmod 755 {} \;

# Fix Python file permissions (644 - readable by all, writable by owner)
echo "🐍 Fixing Python file permissions (644)..."
find "$APP_DIR" -type f -name "*.py" -exec chmod 644 {} \;

# Fix executable files (755)
echo "⚙️  Fixing executable permissions (755)..."
chmod 755 "$APP_DIR/manage.py"
chmod 755 "$APP_DIR/venv/bin/gunicorn"
chmod 755 "$APP_DIR/venv/bin/python*"

# Fix database file (664 - readable/writable by owner and group)
echo "💾 Fixing database permissions (664)..."
chmod 664 "$APP_DIR/db.sqlite3" 2>/dev/null || echo "  (db.sqlite3 not found or already correct)"

# Fix media directory (775 - writable by owner and group)
echo "📸 Fixing media directory permissions (775)..."
chmod 775 "$APP_DIR/media" 2>/dev/null || echo "  (media directory not found)"
find "$APP_DIR/media" -type d -exec chmod 775 {} \; 2>/dev/null
find "$APP_DIR/media" -type f -exec chmod 664 {} \; 2>/dev/null

# Fix staticfiles directory (755)
echo "🎨 Fixing staticfiles directory permissions (755)..."
chmod 755 "$APP_DIR/staticfiles" 2>/dev/null || echo "  (staticfiles directory not found)"
find "$APP_DIR/staticfiles" -type d -exec chmod 755 {} \; 2>/dev/null
find "$APP_DIR/staticfiles" -type f -exec chmod 644 {} \; 2>/dev/null

# Fix logs directory (775 - writable for logging)
echo "📝 Fixing logs directory permissions (775)..."
mkdir -p "$APP_DIR/logs"
chmod 775 "$APP_DIR/logs"
chmod 664 "$APP_DIR/logs"/*.log 2>/dev/null || echo "  (no log files found)"

# Fix templates directory (755)
echo "📄 Fixing templates directory permissions (755)..."
chmod 755 "$APP_DIR/templates" 2>/dev/null || echo "  (templates directory not found)"
find "$APP_DIR/templates" -type d -exec chmod 755 {} \; 2>/dev/null
find "$APP_DIR/templates" -type f -exec chmod 644 {} \; 2>/dev/null

# Fix .env file (600 - readable/writable only by owner for security)
echo "🔐 Fixing .env file permissions (600)..."
chmod 600 "$APP_DIR/pod.env" 2>/dev/null || echo "  (pod.env not found)"

echo ""
echo "=========================================="
echo "✅ Permissions Fixed!"
echo "=========================================="
echo ""
echo "Summary:"
echo "  • Directories: 755 (readable/executable by all)"
echo "  • Python files: 644 (readable by all)"
echo "  • Database: 664 (readable/writable by owner)"
echo "  • Media: 775 (writable by owner)"
echo "  • Logs: 775 (writable for logging)"
echo "  • .env: 600 (secure - owner only)"
echo ""
echo "Next step: Restart Gunicorn to apply changes"
echo "  ps aux | grep gunicorn | grep -v grep | awk '{print \$2}' | xargs kill -HUP"

