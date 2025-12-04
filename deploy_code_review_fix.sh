#!/bin/bash

echo "🚀 Deploying Code Review Coming Soon Fix..."

# Copy the updated coming soon template
echo "📁 Copying updated coming_soon.html template..."
scp /Users/iamaditya010/Documents/Code/dataengineeringapp/templates/coming_soon.html root@206.189.130.253:/opt/datakru/datakru/templates/

# Copy the updated coming soon router
echo "📁 Copying updated coming_soon.py router..."
scp /Users/iamaditya010/Documents/Code/dataengineeringapp/app/routers/coming_soon.py root@206.189.130.253:/opt/datakru/datakru/app/routers/

# Copy the updated main page with Code Review footer link
echo "📁 Copying updated enhanced_index.html..."
scp /Users/iamaditya010/Documents/Code/dataengineeringapp/templates/enhanced_index.html root@206.189.130.253:/opt/datakru/datakru/templates/

# Restart the service
echo "🔄 Restarting DataKru service..."
ssh root@206.189.130.253 "systemctl restart datakru"

echo "✅ Deployment complete!"
echo "🎯 Now visit: https://datakru.com/code-review"
echo "📋 You should see Code Review specific features:"
echo "   - Automated Review (AI-powered code analysis)"
echo "   - Bug Detection (Find issues early)"
echo "   - Quality Metrics (Track code quality)"
echo "   - Team Collaboration (Review workflows)"
