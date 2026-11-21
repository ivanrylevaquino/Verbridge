-- Optional MySQL 8+ schema. Local development uses SQLite automatically.
--
-- To create the tables (after creating a database and a user for it):
--   mysql -u YOUR_USER -p YOUR_DATABASE < database/schema.sql

CREATE TABLE IF NOT EXISTS users (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    display_name  VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NULL,          -- Leave NULL if you later use a social login instead.
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cups (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     INT UNSIGNED NULL,
    cup_key     VARCHAR(64) NULL,
    name        VARCHAR(160) NOT NULL,
    description VARCHAR(500) NOT NULL DEFAULT '',
    is_default  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cups_user (user_id),
    CONSTRAINT fk_cups_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS vocabulary_entries (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    term          VARCHAR(500) NOT NULL,
    entry_type    VARCHAR(32) NOT NULL DEFAULT 'word',
    language_code VARCHAR(16) NOT NULL,
    meaning       TEXT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cup_vocabulary (
    cup_id        BIGINT UNSIGNED NOT NULL,
    vocabulary_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (cup_id, vocabulary_id),
    CONSTRAINT fk_cup_vocab_cup FOREIGN KEY (cup_id) REFERENCES cups (id) ON DELETE CASCADE,
    CONSTRAINT fk_cup_vocab_entry FOREIGN KEY (vocabulary_id) REFERENCES vocabulary_entries (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS practice_sessions (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cup_id        BIGINT UNSIGNED NOT NULL,
    vocabulary_id BIGINT UNSIGNED NULL,
    language_code VARCHAR(16) NOT NULL,
    started_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_practice_cup_date (cup_id, started_at),
    CONSTRAINT fk_practice_cup FOREIGN KEY (cup_id) REFERENCES cups (id) ON DELETE CASCADE,
    CONSTRAINT fk_practice_vocab FOREIGN KEY (vocabulary_id) REFERENCES vocabulary_entries (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sentences (
    id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    session_id         BIGINT UNSIGNED NOT NULL,
    sentence_type      VARCHAR(32) NOT NULL,
    original_text      TEXT NOT NULL,
    translated_text    TEXT NULL,
    translation_status VARCHAR(32) NOT NULL DEFAULT 'not_requested',
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sentence_session FOREIGN KEY (session_id) REFERENCES practice_sessions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user_progress (
    id                BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id           INT UNSIGNED NULL,
    cup_id            BIGINT UNSIGNED NOT NULL,
    vocabulary_id     BIGINT UNSIGNED NULL,
    practice_count    INT UNSIGNED NOT NULL DEFAULT 0,
    last_practiced_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_progress_cup_vocab (cup_id, vocabulary_id),
    CONSTRAINT fk_progress_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_progress_cup FOREIGN KEY (cup_id) REFERENCES cups (id) ON DELETE CASCADE,
    CONSTRAINT fk_progress_vocab FOREIGN KEY (vocabulary_id) REFERENCES vocabulary_entries (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS translation_history (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NULL,        -- NULL means an anonymous (not logged in) translation.
    source_language VARCHAR(16) NOT NULL,
    target_language VARCHAR(16) NOT NULL,
    source_text     TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    romanized_text  TEXT NULL,                -- Filled only when the target language is non-Latin.
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_history_user_created (user_id, created_at),
    CONSTRAINT fk_history_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS translations (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    sentence_id     BIGINT UNSIGNED NULL,
    vocabulary_id   BIGINT UNSIGNED NULL,
    source_language VARCHAR(16) NOT NULL,
    target_language VARCHAR(16) NOT NULL,
    source_text     TEXT NOT NULL,
    translated_text TEXT NULL,
    status          VARCHAR(32) NOT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_translation_sentence (sentence_id),
    INDEX idx_translation_vocabulary (vocabulary_id),
    CONSTRAINT fk_translation_sentence FOREIGN KEY (sentence_id) REFERENCES sentences (id) ON DELETE CASCADE,
    CONSTRAINT fk_translation_vocabulary FOREIGN KEY (vocabulary_id) REFERENCES vocabulary_entries (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS chat_conversations (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id    INT UNSIGNED NULL,
    title      VARCHAR(200) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_conversation_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS chat_messages (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id BIGINT UNSIGNED NOT NULL,
    role            ENUM('user', 'assistant', 'system') NOT NULL,
    content         TEXT NOT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_messages_conversation (conversation_id, created_at),
    CONSTRAINT fk_message_conversation FOREIGN KEY (conversation_id)
        REFERENCES chat_conversations (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
