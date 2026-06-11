-- ====================================================
-- RLuckyPlay Bot — миграция данных для Railway
-- Запусти этот файл в Railway PostgreSQL после создания БД
-- ====================================================

-- Таблица игроков
CREATE TABLE IF NOT EXISTS players (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT NOT NULL UNIQUE,
    username TEXT,
    name TEXT,
    mode TEXT DEFAULT 'play',
    cups INTEGER DEFAULT 0,
    bonus_games INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    last_day DATE,
    started_at TIMESTAMP DEFAULT now(),
    casino_spins INTEGER DEFAULT 0,
    casino_stars INTEGER DEFAULT 0,
    casino_total_spins INTEGER DEFAULT 0,
    casino_dice_spins INTEGER DEFAULT 0
);

-- Таблица логов
CREATE TABLE IF NOT EXISTS game_log (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT NOT NULL,
    played_at TIMESTAMP DEFAULT now()
);

-- ====================================================
-- ДАННЫЕ ИГРОКОВ (перенос существующих)
-- ====================================================
INSERT INTO players (id, telegram_id, username, name, mode, cups, bonus_games, streak, last_day, started_at, casino_spins, casino_stars, casino_total_spins, casino_dice_spins)
VALUES
    (1, 5950581044, 'alextuy', '𝙖𝙡𝙚𝙭 | (𝙣𝙤𝙩 𝙥𝙧𝙞𝙢𝙚😭)', 'play', 32, 0, 0, NULL, '2026-05-21 17:05:38.391137', 0, 0, 0, 0),
    (4, 8308702902, 'ya_lixe', '𝙡𝙞𝙭𝙚 | 𝙤𝙣𝙚𝙧', 'casino', 5, 0, 0, NULL, '2026-05-21 17:08:34.371131', 71, 9963, 49, 80)
ON CONFLICT (telegram_id) DO UPDATE SET
    username = EXCLUDED.username,
    name = EXCLUDED.name,
    mode = EXCLUDED.mode,
    cups = EXCLUDED.cups,
    casino_spins = EXCLUDED.casino_spins,
    casino_stars = EXCLUDED.casino_stars,
    casino_total_spins = EXCLUDED.casino_total_spins,
    casino_dice_spins = EXCLUDED.casino_dice_spins;

-- ====================================================
-- ДАННЫЕ ЛОГОВ
-- ====================================================
INSERT INTO game_log (id, telegram_id, played_at) VALUES
    (1, 8308702902, '2026-05-21 17:08:34.409776'),
    (2, 5950581044, '2026-05-21 17:10:49.144429'),
    (3, 5950581044, '2026-05-21 17:10:51.695021'),
    (4, 5950581044, '2026-05-21 17:10:53.324423'),
    (5, 5950581044, '2026-05-21 18:46:52.531182'),
    (6, 5950581044, '2026-05-21 18:46:53.956692'),
    (7, 5950581044, '2026-05-21 18:46:55.601154'),
    (8, 5950581044, '2026-05-22 07:40:56.56847'),
    (9, 5950581044, '2026-05-22 07:40:58.350755'),
    (10, 5950581044, '2026-05-22 07:41:00.113526'),
    (11, 5950581044, '2026-05-22 16:44:52.591142')
ON CONFLICT DO NOTHING;

-- Синхронизируем sequences чтобы новые записи не конфликтовали
SELECT setval('players_id_seq', (SELECT MAX(id) FROM players));
SELECT setval('game_log_id_seq', (SELECT MAX(id) FROM game_log));
