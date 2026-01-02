#!/bin/bash

echo "🔍 DIAGNOSING Domain Issue: datakru.com"
echo "======================================="

# 1. Check DNS resolution
echo "📡 DNS Resolution Check:"
echo "Checking if datakru.com points to 206.189.130.253..."
nslookup datakru.com

echo -e "\nChecking www.datakru.com..."
nslookup www.datakru.com

# 2. Check Nginx configuration
echo -e "\n🔧 Nginx Configuration Check:"
echo "Current datakru.com configuration:"
cat /etc/nginx/sites-enabled/datakru

# 3. Check if Nginx is listening on correct ports
echo -e "\n🔌 Port Listening Check:"
netstat -tlnp | grep -E ':80|:443'

# 4. Check Nginx error logs
echo -e "\n📋 Recent Nginx Errors:"
tail -10 /var/log/nginx/error.log

# 5. Test local connectivity
echo -e "\n🧪 Local Connectivity Tests:"
echo "Testing localhost (should work):"
curl -s -o /dev/null -w "%{http_code}" http://localhost/ && echo " - OK" || echo " - FAILED"

echo "Testing 127.0.0.1 (should work):"
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1/ && echo " - OK" || echo " - FAILED"

echo "Testing IP directly (should work):"
curl -s -o /dev/null -w "%{http_code}" http://206.189.130.253/ && echo " - OK" || echo " - FAILED"

# 6. Check if there are multiple server blocks
echo -e "\n📄 All Nginx Server Blocks:"
grep -r "server_name.*datakru" /etc/nginx/sites-enabled/

# 7. Test domain resolution from server
echo -e "\n🌐 Domain Resolution from Server:"
ping -c 2 datakru.com
