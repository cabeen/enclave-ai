#!/bin/sh
# Setup LiteLLM API Keys
# This script creates user API keys in LiteLLM's database
# Run this after LiteLLM is started for the first time

set -e

LITELLM_URL="${LITELLM_URL:-http://localhost:4000}"
MASTER_KEY="${LITELLM_MASTER_KEY}"

if [ -z "$MASTER_KEY" ]; then
    echo "Error: LITELLM_MASTER_KEY environment variable not set"
    exit 1
fi

echo "Setting up LiteLLM API keys..."

# Wait for LiteLLM to be ready
echo "Waiting for LiteLLM to be ready..."
i=1
while [ $i -le 30 ]; do
    # Try to reach LiteLLM's model/info endpoint with master key
    if curl -s -f "${LITELLM_URL}/model/info" \
        -H "Authorization: Bearer ${MASTER_KEY}" > /dev/null 2>&1; then
        echo "LiteLLM is ready!"
        break
    fi
    echo "Waiting... ($i/30)"
    sleep 2
    i=$((i + 1))
done

# Function to create or update a key
create_key() {
    KEY=$1
    USER_ID=$2
    MAX_BUDGET=$3
    MODELS=$4

    echo "Creating key: $KEY for user: $USER_ID"

    # Check if key already exists
    RESPONSE=$(curl -s -X GET "${LITELLM_URL}/key/info?key=${KEY}" \
        -H "Authorization: Bearer ${MASTER_KEY}" 2>&1)

    if echo "$RESPONSE" | grep -q "not_found_error"; then
        # Key doesn't exist, create it
        RESULT=$(curl -s -X POST "${LITELLM_URL}/key/generate" \
            -H "Authorization: Bearer ${MASTER_KEY}" \
            -H "Content-Type: application/json" \
            -d "{
                \"key\": \"${KEY}\",
                \"user_id\": \"${USER_ID}\",
                \"max_budget\": ${MAX_BUDGET},
                \"budget_duration\": \"30d\",
                \"models\": ${MODELS}
            }")

        # Check if creation was successful by looking for "key" in response
        if echo "$RESULT" | grep -q '"key"'; then
            echo "✓ Created successfully"
        else
            echo "✗ Failed: $RESULT"
        fi
    else
        echo "✓ Key already exists"
    fi
}

# Create keys for all users from organization_config.py
create_key "sk-user-2ccffddf" "cabeen@gmail.com" 1000.00 '["*"]'
create_key "sk-admin-001" "admin@example.com" 1000.00 '["*"]'
create_key "sk-user-001" "user@example.com" 100.00 '["ollama/llama3.1:8b", "ollama/llama3.1:70b", "ollama/mistral:7b", "gpt-3.5-turbo"]'
create_key "sk-child-001" "child@example.com" 0.00 '["ollama/llama3.1:8b", "ollama/mistral:7b"]'

echo ""
echo "✅ LiteLLM API keys setup complete!"
