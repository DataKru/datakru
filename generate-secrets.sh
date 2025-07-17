#!/bin/bash

# DataKru Secure Password Generator
# This script generates secure passwords and secrets for your deployment

echo "🔐 DataKru Secure Password Generator"
echo "===================================="
echo ""

# Function to generate secure password
generate_password() {
    local length=${1:-32}
    # Use OpenSSL to generate random password
    openssl rand -base64 $length | tr -d "=+/" | cut -c1-$length
}

# Function to generate JWT secret
generate_jwt_secret() {
    # Generate 64 character JWT secret
    openssl rand -hex 32
}

echo "📧 1. EMAIL FOR SSL CERTIFICATES"
echo "================================="
echo "Enter your email address for SSL certificate notifications:"
echo "Examples: admin@yourcompany.com, your-email@gmail.com"
echo ""
read -p "Your email: " SSL_EMAIL
echo ""

echo "🔑 2. GENERATING SECURE PASSWORDS"
echo "================================="
echo ""

# Generate passwords
MYSQL_ROOT_PASSWORD=$(generate_password 24)
MYSQL_USER_PASSWORD=$(generate_password 24)
JWT_SECRET=$(generate_jwt_secret)

echo "✅ Generated secure passwords:"
echo ""
echo "📊 MySQL Root Password:"
echo "$MYSQL_ROOT_PASSWORD"
echo ""
echo "👤 MySQL User Password:"
echo "$MYSQL_USER_PASSWORD"
echo ""
echo "🔐 JWT Secret Key:"
echo "$JWT_SECRET"
echo ""

# Save to file for reference
cat > .deployment-secrets << EOF
# DataKru Deployment Secrets
# Generated on: $(date)
# 
# ⚠️  IMPORTANT: Keep this file secure and don't commit to version control!

SSL_EMAIL=$SSL_EMAIL
MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD
MYSQL_USER_PASSWORD=$MYSQL_USER_PASSWORD
JWT_SECRET=$JWT_SECRET

# To use these in quick-setup.sh, copy and paste the values when prompted
EOF

echo "💾 SAVED TO FILE"
echo "================"
echo "Secrets saved to: .deployment-secrets"
echo ""
echo "🔒 SECURITY NOTES:"
echo "- Keep the .deployment-secrets file secure"
echo "- Don't commit it to version control"
echo "- Consider using a password manager"
echo ""
echo "🚀 NEXT STEPS:"
echo "1. Run: ./deploy/quick-setup.sh"
echo "2. Copy and paste these values when prompted"
echo ""
echo "📋 QUICK REFERENCE:"
echo "==================="
echo "Email: $SSL_EMAIL"
echo "MySQL Root Password: $MYSQL_ROOT_PASSWORD"
echo "MySQL User Password: $MYSQL_USER_PASSWORD"
echo "JWT Secret: $JWT_SECRET" 