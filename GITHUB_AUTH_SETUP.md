# GitHub Authentication Setup (2FA Enabled)

Since you have 2FA enabled, you need to use either:
1. **Personal Access Token (PAT)** - Recommended for HTTPS
2. **SSH Keys** - Best for long-term use

---

## Option 1: Personal Access Token (PAT) - Quick Fix

### Step 1: Create Personal Access Token on GitHub

1. Go to GitHub: https://github.com/settings/tokens
2. Click **"Generate new token"** → **"Generate new token (classic)"**
3. Give it a name: `DataKru Dev Server`
4. Select scopes:
   - ✅ `repo` (Full control of private repositories)
5. Click **"Generate token"**
6. **Copy the token immediately** (you won't see it again!)

### Step 2: Use Token to Clone

```bash
# On server
cd /opt/datakru

# Clone using token (replace YOUR_TOKEN with actual token)
git clone -b dev https://YOUR_TOKEN@github.com/DataKru/datakru.git datakru_dev

# OR use username:token format
git clone -b dev https://iamaditya00010:YOUR_TOKEN@github.com/DataKru/datakru.git datakru_dev
```

**Note:** The token will be visible in command history. Better to use SSH or configure credential helper.

### Step 3: Configure Git Credential Helper (Recommended)

```bash
# On server
git config --global credential.helper store

# Then clone (it will prompt for username and password)
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
# Username: iamaditya00010
# Password: YOUR_PERSONAL_ACCESS_TOKEN (not your GitHub password!)
```

---

## Option 2: SSH Keys - Best for Long-term

### Step 1: Generate SSH Key on Server

```bash
# On server
ssh-keygen -t ed25519 -C "datakru-dev-server"
# Press Enter to accept default location
# Press Enter twice for no passphrase (or set one if you prefer)
```

### Step 2: Copy Public Key

```bash
# On server
cat ~/.ssh/id_ed25519.pub
# Copy the entire output
```

### Step 3: Add SSH Key to GitHub

1. Go to: https://github.com/settings/keys
2. Click **"New SSH key"**
3. Title: `DataKru Dev Server`
4. Key: Paste the public key you copied
5. Click **"Add SSH key"**

### Step 4: Test SSH Connection

```bash
# On server
ssh -T git@github.com
# Should say: "Hi iamaditya00010! You've successfully authenticated..."
```

### Step 5: Clone Using SSH

```bash
# On server
cd /opt/datakru
git clone -b dev git@github.com:DataKru/datakru.git datakru_dev
```

---

## Option 3: Use Existing SSH Key (If You Have One)

If you already have SSH keys set up on the server:

```bash
# Check if SSH key exists
ls -la ~/.ssh/

# If you see id_rsa.pub or id_ed25519.pub, copy it:
cat ~/.ssh/id_ed25519.pub
# OR
cat ~/.ssh/id_rsa.pub

# Add this key to GitHub (same as Step 3 above)
# Then clone with SSH:
git clone -b dev git@github.com:DataKru/datakru.git datakru_dev
```

---

## Quick Solution: Use PAT with Credential Helper

**Fastest way to get it working:**

```bash
# On server
cd /opt/datakru

# Configure credential helper
git config --global credential.helper store

# Clone (will prompt for credentials)
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev

# When prompted:
# Username: iamaditya00010
# Password: <paste your Personal Access Token here>
```

After first use, credentials are saved and you won't need to enter them again.

---

## Verify Setup

After cloning, verify:

```bash
cd /opt/datakru/datakru_dev
git branch
# Should show: * dev

git remote -v
# Should show: origin  https://github.com/DataKru/datakru.git (fetch)
#              origin  https://github.com/DataKru/datakru.git (push)
```

---

## Security Notes

1. **Personal Access Tokens:**
   - Store securely
   - Don't commit to git
   - Can revoke anytime on GitHub

2. **SSH Keys:**
   - More secure
   - No token to manage
   - Better for automation

3. **Credential Helper:**
   - Stores credentials in plain text
   - Only use on trusted servers
   - File location: `~/.git-credentials`

---

## Troubleshooting

### "Permission denied (publickey)"
- SSH key not added to GitHub
- Wrong SSH key being used
- Test: `ssh -T git@github.com`

### "Invalid username or token"
- Token expired or revoked
- Wrong token used
- Generate new token

### "Repository not found"
- Token doesn't have `repo` scope
- Repository is private and token doesn't have access
- Check repository permissions

---

**Recommended: Use SSH Keys for long-term, or PAT with credential helper for quick setup.**
