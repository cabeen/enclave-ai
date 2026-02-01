"""Database connection management using asyncpg."""

import asyncpg
from typing import Optional
import logging

from . import config

logger = logging.getLogger(__name__)

# Global connection pool
_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    """Get or create the database connection pool."""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            config.DATABASE_URL,
            min_size=2,
            max_size=10,
            command_timeout=60
        )
        logger.info("Database connection pool created")
    return _pool


async def close_pool():
    """Close the database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("Database connection pool closed")


def split_sql_statements(sql: str) -> list:
    """Split SQL into individual statements, handling comments, strings, and dollar-quoting."""
    statements = []
    current = []
    in_string = False
    in_comment = False
    in_block_comment = False
    in_dollar_quote = False
    dollar_quote_tag = ""
    i = 0

    while i < len(sql):
        char = sql[i]

        # Handle dollar-quoting (PostgreSQL $$ or $tag$)
        if not in_string and not in_comment and not in_block_comment and char == '$':
            # Look for dollar quote tag
            j = i + 1
            while j < len(sql) and (sql[j].isalnum() or sql[j] == '_'):
                j += 1
            if j < len(sql) and sql[j] == '$':
                tag = sql[i:j+1]
                if in_dollar_quote and tag == dollar_quote_tag:
                    # End of dollar-quoted string
                    in_dollar_quote = False
                    current.append(tag)
                    i = j
                elif not in_dollar_quote:
                    # Start of dollar-quoted string
                    in_dollar_quote = True
                    dollar_quote_tag = tag
                    current.append(tag)
                    i = j
                else:
                    current.append(char)
            else:
                current.append(char)
        # Handle block comments
        elif not in_string and not in_comment and not in_dollar_quote and i + 1 < len(sql) and sql[i:i+2] == '/*':
            in_block_comment = True
            current.append(char)
            i += 1
            current.append(sql[i])
        elif in_block_comment and i + 1 < len(sql) and sql[i:i+2] == '*/':
            in_block_comment = False
            current.append(char)
            i += 1
            current.append(sql[i])
        # Handle line comments
        elif not in_string and not in_block_comment and not in_dollar_quote and i + 1 < len(sql) and sql[i:i+2] == '--':
            in_comment = True
            current.append(char)
        elif in_comment and char == '\n':
            in_comment = False
            current.append(char)
        # Handle strings
        elif not in_comment and not in_block_comment and not in_dollar_quote and char == "'":
            in_string = not in_string
            current.append(char)
        # Handle statement terminator
        elif not in_string and not in_comment and not in_block_comment and not in_dollar_quote and char == ';':
            stmt = ''.join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(char)

        i += 1

    # Don't forget the last statement if it doesn't end with semicolon
    stmt = ''.join(current).strip()
    if stmt:
        statements.append(stmt)

    return [s for s in statements if s and not s.startswith('--')]


async def init_db():
    """Initialize database schema if not exists."""
    pool = await get_pool()

    # Read and execute migration files
    import os
    migrations_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'migrations')

    async with pool.acquire() as conn:
        # Create migrations tracking table
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS schema_migrations (
                id SERIAL PRIMARY KEY,
                filename VARCHAR(255) UNIQUE NOT NULL,
                applied_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')

        # Get applied migrations
        applied = await conn.fetch('SELECT filename FROM schema_migrations')
        applied_files = {row['filename'] for row in applied}

        # Get migration files
        if os.path.exists(migrations_dir):
            migration_files = sorted([f for f in os.listdir(migrations_dir) if f.endswith('.sql')])

            for filename in migration_files:
                if filename not in applied_files:
                    filepath = os.path.join(migrations_dir, filename)
                    with open(filepath, 'r') as f:
                        sql = f.read()

                    logger.info(f"Applying migration: {filename}")

                    # Split and execute each statement separately
                    statements = split_sql_statements(sql)
                    for stmt in statements:
                        if stmt.strip():
                            try:
                                await conn.execute(stmt)
                            except Exception as e:
                                logger.error(f"Error executing statement: {e}\nStatement: {stmt[:100]}...")
                                raise

                    await conn.execute(
                        'INSERT INTO schema_migrations (filename) VALUES ($1)',
                        filename
                    )
                    logger.info(f"Migration applied: {filename}")
