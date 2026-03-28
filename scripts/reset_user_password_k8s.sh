#!/bin/bash
# Reset a datakru user's password (run from laptop; requires KUBECONFIG and cluster access).
# Usage: ./scripts/reset_user_password_k8s.sh <username> <new_password>
# Example: ./scripts/reset_user_password_k8s.sh iamaditya010 MyNewPass123

set -e
USERNAME="${1:?Usage: $0 <username> <new_password>}"
NEW_PASS="${2:?Usage: $0 <username> <new_password>}"
# Pass password via base64 so special characters are safe
NEW_PASS_B64=$(echo -n "$NEW_PASS" | base64)

echo "Resetting password for user: $USERNAME"
kubectl exec -n datakru-prod deployment/datakru-app -- python -c "
import base64
from app.database import SessionLocal
from app.services.auth import get_password_hash
from app.models.user import User
new_pass = base64.b64decode('$NEW_PASS_B64').decode()
db = SessionLocal()
u = db.query(User).filter(User.username=='$USERNAME').first()
if u:
    u.hashed_password = get_password_hash(new_pass)
    db.commit()
    print('Password updated successfully for', repr('$USERNAME'))
else:
    print('User not found:', repr('$USERNAME'))
    exit(1)
db.close()
"
echo "Done. You can now log in with username: $USERNAME and your new password."
