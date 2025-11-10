# Organization Configuration for Enclave AI - Signal Edition
# This file defines user permissions, budgets, and allowed models

ORGANIZATION_CONFIG = {
    # Example admin user
    "admin@example.com": {
        "role": "admin",
        "litellm_key": "sk-admin-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "signal_enabled": True,
        "signal_phone_numbers": ["+12125551234"],
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    },
    # Example standard user
    "user@example.com": {
        "role": "standard",
        "litellm_key": "sk-user-001",
        "allowed_models": [
            "ollama/llama3.1:70b",
            "ollama/llama3.1:8b",
            "ollama/mistral:7b",
            "gpt-3.5-turbo",
            "claude-3-sonnet-20240229"
        ],
        "monthly_budget": 100.00,
        "privacy_mode": "balanced",
        "cloud_allowed": True,
        "signal_enabled": True,
        "signal_phone_numbers": ["+15551234567"],
        "signal_rate_limits": {
            "messages_per_hour": 20,
            "messages_per_day": 200
        }
    },
    # Example restricted user (local models only)
    "child@example.com": {
        "role": "restricted",
        "litellm_key": "sk-child-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/mistral:7b"
        ],
        "monthly_budget": 0.00,  # No cloud budget
        "privacy_mode": "strict",
        "cloud_allowed": False,
        "signal_enabled": True,
        "signal_phone_numbers": ["+15559876543"],
        "signal_rate_limits": {
            "messages_per_hour": 10,
            "messages_per_day": 50
        }
    },
    "cabeen@gmail.com": {
        "role": "admin",
        "litellm_key": "sk-MuCPmDHpupzZomuPgtzGdg",  # Generated via LiteLLM /key/generate
        "allowed_models": ["*"],
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "signal_enabled": True,
        "registration_password": "mountain-river-2024",
        "password_used": False,
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    }
}

# Field Descriptions:
#
# role: "admin", "standard", or "restricted"
#   - Determines permission level and UI features
#
# litellm_key: Unique API key for this user in LiteLLM
#   - Format: sk-{role}-{unique_id}
#   - Must be unique across all users
#
# allowed_models: List of model identifiers this user can access
#   - Use ["*"] for all models
#   - Format: "provider/model:version" (e.g., "ollama/llama3.1:8b")
#   - Common models:
#     * ollama/llama3.1:8b (local, free)
#     * ollama/llama3.1:70b (local, free, requires GPU)
#     * gpt-3.5-turbo (OpenAI, $)
#     * gpt-4 (OpenAI, $$)
#     * claude-3-sonnet-20240229 (Anthropic, $)
#     * bedrock/anthropic.claude-3-sonnet (AWS Bedrock, $)
#
# monthly_budget: Maximum monthly spend in USD
#   - Enforced by LiteLLM
#   - 0.00 for local-only users
#
# privacy_mode: "strict", "balanced", or "flexible"
#   - strict: Local models only
#   - balanced: Prefer local, allow cloud with warnings
#   - flexible: Any model allowed
#
# cloud_allowed: Boolean - whether cloud APIs can be used
#   - False restricts to local models only
#
# signal_enabled: Boolean - whether Signal interface is enabled
#   - Must be True for Signal access
#
# registration_password: One-time password for Signal registration
#   - User sends this password to the bot to link their Signal UUID to their account
#   - Format: any string (recommend: "word-word-year" for memorability)
#   - Example: "mountain-river-2024"
#   - Once used, cannot be reused
#
# password_used: Boolean - whether registration password has been consumed
#   - False: Password is available for registration
#   - True: Password has been used, cannot register again
#
# signal_rate_limits: Message rate limits
#   - messages_per_hour: Max messages per hour
#   - messages_per_day: Max messages per day
#   - Prevents abuse and controls costs
