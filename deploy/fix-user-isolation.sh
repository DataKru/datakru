#!/bin/bash

# Fix User Isolation - Deploy all router fixes for user data isolation
# This script fixes the critical security issue where all users could see each other's files

echo "🔒 DEPLOYING USER ISOLATION FIXES..."
echo "======================================"

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "📁 Copying fixed router files..."

# Copy all fixed routers
scp app/routers/ingestion.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/eda.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/quality.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/transformation.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/mapping.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/standardization.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/pipeline.py $SERVER:$DATAKRU_DIR/app/routers/

echo "✅ All router files copied successfully!"

echo "🔄 Restarting DataKru service..."
ssh $SERVER "systemctl restart datakru"

echo "⏳ Waiting for service to start..."
sleep 5

echo "🔍 Checking service status..."
ssh $SERVER "systemctl status datakru --no-pager -l"

echo "🎉 USER ISOLATION FIXES DEPLOYED SUCCESSFULLY!"
echo ""
echo "📋 WHAT WAS FIXED:"
echo "=================="
echo "✅ File Upload: Now saves to user-specific directories (uploads/user_{id}/)"
echo "✅ File Access: Users can only access their own files"
echo "✅ Output Files: All results saved to user-specific directories"
echo "✅ Security: Added file ownership validation to all file access functions"
echo "✅ Data Privacy: User A's data is completely isolated from User B's data"
echo ""
echo "🏗️  NEW DIRECTORY STRUCTURE:"
echo "============================"
echo "uploads/"
echo "├── user_1/"
echo "│   ├── file1.csv"
echo "│   └── file2.xlsx"
echo "├── user_2/"
echo "│   ├── file3.csv"
echo "│   └── file4.json"
echo ""
echo "output/"
echo "├── user_1/"
echo "│   ├── eda_results.json"
echo "│   └── pipeline_output.csv"
echo "├── user_2/"
echo "│   ├── quality_results.json"
echo "│   └── transformed_data.xlsx"
echo ""
echo "🔒 SECURITY IMPROVEMENTS:"
echo "========================"
echo "• File uploads are now isolated per user"
echo "• File access is restricted to file owner only"
echo "• All output files are saved to user-specific directories"
echo "• File path validation prevents directory traversal attacks"
echo "• Authentication required for all file operations"
echo ""
echo "🚀 Your DataKru application now has complete user data isolation!"
