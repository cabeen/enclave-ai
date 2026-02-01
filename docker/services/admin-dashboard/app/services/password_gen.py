"""Registration password generator."""

import secrets
import random

# Word lists for generating memorable passwords
ADJECTIVES = [
    "happy", "brave", "swift", "calm", "bright", "warm", "cool", "wise",
    "kind", "bold", "fair", "keen", "pure", "safe", "true", "deep",
    "free", "glad", "neat", "soft", "strong", "quick", "clear", "fresh"
]

NOUNS = [
    "river", "mountain", "forest", "ocean", "meadow", "valley", "garden",
    "sunset", "sunrise", "rainbow", "breeze", "storm", "cloud", "star",
    "moon", "light", "wave", "stone", "tree", "bird", "wind", "lake",
    "field", "hill"
]


def generate_registration_password() -> str:
    """
    Generate a memorable registration password.

    Format: adjective-noun-year (e.g., "happy-river-2024")
    This format is easy to communicate verbally while being secure enough
    for single-use registration.
    """
    adjective = secrets.choice(ADJECTIVES)
    noun = secrets.choice(NOUNS)
    year = random.randint(2020, 2030)

    return f"{adjective}-{noun}-{year}"


def generate_secure_token(length: int = 32) -> str:
    """Generate a secure random token."""
    return secrets.token_hex(length)


def generate_api_key_suffix() -> str:
    """Generate a suffix for API keys."""
    return secrets.token_hex(16)
