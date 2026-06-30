#!/usr/bin/env bash
# Generate local secrets and print next steps. Does not overwrite existing .env.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$ROOT/.env"

if [[ -f "$ENV_FILE" ]]; then
  echo ".env already exists — not overwriting."
else
  cp "$ROOT/.env.example" "$ENV_FILE"
  SECRET_KEY=$(openssl rand -hex 32)
  TOKEN_KEY=$(python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')
  {
    echo ""
    echo "SECRET_KEY=$SECRET_KEY"
    echo "TOKEN_ENCRYPTION_KEY=$TOKEN_KEY"
  } >> "$ENV_FILE"
  echo "Created .env with generated SECRET_KEY and TOKEN_ENCRYPTION_KEY."
fi

echo ""
echo "Edit .env and set:"
echo "  WIKIMEDIA_OAUTH_CLIENT_ID"
echo "  WIKIMEDIA_OAUTH_CLIENT_SECRET"
echo "  INITIAL_ADMIN_USERNAME=<your Wikimedia username>"
echo ""
echo "On Meta-Wiki OAuth consumer, add callback URL (prefix match OK):"
echo "  http://localhost:8000/"
echo ""
echo "Then run:"
echo "  docker compose up -d db redis"
echo "  docker compose up backend"
echo "  cd frontend && npm install && npm run dev"
echo ""
echo "Open http://localhost:5173 and click login."