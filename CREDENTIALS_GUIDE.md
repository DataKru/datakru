# 🔐 DataKru Credentials & Secrets Guide

This guide explains where to get and how to generate all the credentials needed for deploying DataKru to Kubernetes.

## 📧 Email for SSL Certificates

### **What it's for:**
- **Let's Encrypt** (free SSL provider) requires an email for certificate notifications
- You'll receive emails about certificate expiration (though auto-renewal should handle this)
- Required for automatic HTTPS setup

### **Where to get it:**
**Use any valid email address you have access to:**

```bash
# Examples:
your-email@gmail.com
admin@yourcompany.com
ssl-notifications@yourdomain.com
```

### **Recommendations:**
- Use an email you check regularly
- Consider creating a dedicated email for infrastructure notifications
- Don't use a temporary/disposable email

## 🔑 Database Passwords

You need **2 secure passwords** for MySQL:

### **1. MySQL Root Password**
- Master admin password for MySQL database server
- Used for database administration
- Should be very secure (24+ characters)

### **2. MySQL User Password** 
- Password for the application database user (`dataeng_user`)
- Used by the DataKru application to connect to database
- Should be secure (24+ characters)

## 🎫 JWT Secret Key

### **What it's for:**
- Encrypts and signs authentication tokens
- Used for user login sessions
- Critical for application security

### **Requirements:**
- Should be a long, random string (64+ characters)
- Must be kept absolutely secret
- Different for each environment (dev/staging/prod)

## 🚀 Easy Way: Use the Password Generator

I've created a script that generates all secure credentials for you:

```bash
# Run the password generator
./generate-secrets.sh
```

**This script will:**
1. Ask for your email address
2. Generate secure passwords automatically
3. Create a `.deployment-secrets` file with all credentials
4. Show you exactly what to enter during setup

### **Example output:**
```
📧 EMAIL FOR SSL CERTIFICATES
Your email: admin@yourcompany.com

🔑 GENERATING SECURE PASSWORDS
✅ Generated secure passwords:

📊 MySQL Root Password: Kx9mP2nQ8vR5wL7tY4bN6cX1
👤 MySQL User Password: Fj8kL3nM9pQ2sT6vY1bC4xZ7
🔐 JWT Secret Key: a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u1v2w3x4y5z6
```

## 🛠️ Manual Generation (Alternative)

If you prefer to generate credentials manually:

### **For Passwords:**
```bash
# Generate 24-character password
openssl rand -base64 24 | tr -d "=+/" | cut -c1-24

# Or use a password manager like:
# - 1Password
# - LastPass  
# - Bitwarden
# - macOS Keychain
```

### **For JWT Secret:**
```bash
# Generate 64-character hex string
openssl rand -hex 32

# Or generate base64 string
openssl rand -base64 64 | tr -d "\n"
```

### **Password Requirements:**
- **Length**: 20+ characters (24+ recommended)
- **Complexity**: Mix of letters, numbers, symbols
- **Uniqueness**: Different for each password
- **Randomness**: Don't use predictable patterns

## 📋 Quick Setup Process

1. **Generate credentials:**
   ```bash
   ./generate-secrets.sh
   ```

2. **Run the setup:**
   ```bash
   ./deploy/quick-setup.sh
   ```

3. **When prompted, enter:**
   - Your email address
   - The generated MySQL root password
   - The generated MySQL user password  
   - The generated JWT secret key

## 🔒 Security Best Practices

### **Email Security:**
- Use a secure email provider
- Enable 2FA on your email account
- Monitor for SSL certificate notifications

### **Password Security:**
- Never reuse these passwords elsewhere
- Store in a secure password manager
- Don't share via email/chat
- Rotate passwords regularly in production

### **Secret Management:**
- Keep the `.deployment-secrets` file secure
- Don't commit secrets to version control (already in .gitignore)
- Consider using dedicated secret management tools for production
- Use different secrets for different environments

## 📂 File Security

The generator creates a `.deployment-secrets` file:

```bash
# This file contains your credentials
cat .deployment-secrets

# It's automatically ignored by git
git status  # Won't show .deployment-secrets
```

### **Keep this file:**
- ✅ On your local machine (secure location)
- ✅ In your password manager
- ✅ In a secure backup
- ❌ Never in version control
- ❌ Never in email/chat/wiki
- ❌ Never on shared systems

## 🚨 What if I lose the credentials?

### **During setup:**
- Re-run `./generate-secrets.sh` to create new ones
- The old ones won't be used if deployment hasn't completed

### **After deployment:**
- Database passwords: Can be rotated through Kubernetes secrets
- JWT secret: Requires user re-authentication when changed
- Email: Can be updated in cert-manager configuration

### **Reset process:**
```bash
# Generate new credentials
./generate-secrets.sh

# Update Kubernetes secrets
kubectl delete secret mysql-secret app-secret -n datakru
./deploy/quick-setup.sh  # Re-run with new credentials
kubectl apply -f k8s/mysql-secret.yaml
kubectl apply -f k8s/app-secret.yaml

# Restart applications to use new secrets
kubectl rollout restart deployment/mysql deployment/datakru-app -n datakru
```

## 🎯 Example Complete Setup

```bash
# 1. Generate all credentials
./generate-secrets.sh
# Enter: admin@yourcompany.com
# Note the generated passwords

# 2. Configure deployment  
./deploy/quick-setup.sh
# Registry: my-datakru-registry
# Domain: datakru.mycompany.com
# Email: admin@yourcompany.com
# MySQL Root Password: [paste generated]
# MySQL User Password: [paste generated]  
# JWT Secret: [paste generated]

# 3. Deploy
./deploy/build-and-push.sh
./deploy/setup-nginx-ingress.sh
./deploy/deploy-to-k8s.sh

# 4. Access your app
# https://datakru.mycompany.com
```

---

**🎉 You're all set!** With these credentials, your DataKru application will be secure and ready for production use. 