CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS operations (
    id             SERIAL PRIMARY KEY,
    date           DATE NOT NULL,
    sum            NUMERIC(14, 2) NOT NULL,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type_operation VARCHAR(20) NOT NULL CHECK (type_operation IN ('income', 'expense'))
);

CREATE TABLE IF NOT EXISTS budget (
    id      SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    month   VARCHAR(7) NOT NULL,
    amount  NUMERIC(14, 2) NOT NULL,
    UNIQUE (user_id, month)
);
