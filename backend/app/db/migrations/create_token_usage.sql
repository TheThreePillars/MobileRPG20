-- Migration: Create token_usage table
-- Description: Track daily OpenAI API token usage for budget management
-- Date: 2026-01-06

CREATE TABLE IF NOT EXISTS token_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL UNIQUE,
    mini_tokens_used INTEGER NOT NULL DEFAULT 0,
    premium_tokens_used INTEGER NOT NULL DEFAULT 0,
    total_requests INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create index on date for efficient queries
CREATE UNIQUE INDEX IF NOT EXISTS idx_token_usage_date ON token_usage(date);

-- Create trigger to update updated_at timestamp
CREATE TRIGGER IF NOT EXISTS update_token_usage_timestamp
AFTER UPDATE ON token_usage
BEGIN
    UPDATE token_usage SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;
