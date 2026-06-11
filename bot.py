import os
import io
import telebot
import random
import time
import threading
import urllib.request
from flask import Flask
from datetime import datetime, timedelta, date
import psycopg2
import psycopg2.extras
from PIL import Image, ImageDraw, ImageFont

def _find_font():
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Ubuntu/Replit
        "/nix/var/nix/profiles/default/share/fonts/truetype/DejaVuSans-Bold.ttf",
        "/run/current-system/sw/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    import subprocess, glob
    for path in candidates:
        if os.path.exists(path):
            return path
    # Поиск через fc-list (nixpacks)
    try:
        out = subprocess.check_output(["fc-list", ":family=DejaVu Sans:style=Bold", "--format=%{file}\n"], timeout=5).decode()
        for line in out.strip().splitlines():
            if line and os.path.exists(line.strip()):
                return line.strip()
    except Exception:
        pass
    # Поиск в nix store
    nix_fonts = glob.glob("/nix/store/*/share/fonts/truetype/DejaVuSans-Bold.ttf")
    if nix_fonts:
        return nix_fonts[0]
    return None

_FONT_BOLD = _find_font()

# ── FLASK HEALTH SERVER — стартует ПЕРВЫМ чтобы healthcheck Railway проходил ──
import logging as _logging
_flask_app = Flask('')

@_flask_app.route('/')
def _home():
    return "I'm alive!"

def _run_flask():
    port = int(os.environ.get("PORT", 6000))
    _logging.getLogger('werkzeug').setLevel(_logging.ERROR)
    _flask_app.run(host='0.0.0.0', port=port)

threading.Thread(target=_run_flask, daemon=True).start()
# ─────────────────────────────────────────────────────────────────────────────

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DATABASE_URL = os.environ["DATABASE_URL"]

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

ADMIN_CHAT_ID = 5950581044

# ===== СПИСОК ОБЯЗАТЕЛЬНЫХ КАНАЛОВ =====
REQUIRED_CHANNELS = [
    {"name": "Канал бота", "url": "https://t.me/RLuckyPlay", "id": "@RLuckyPlay"},
    {"name": "Газанюх",    "url": "https://t.me/redtuy",     "id": "@redtuy"},
]
# ========================================

# ── SHOP PACKAGES ─────────────────────────────────────────────────────────────

SHOP_PACKAGES = {
    "buy_1":    {"games": 1,  "stars": 2,  "label": "1 игра"},
    "buy_15":   {"games": 15, "stars": 20, "label": "15 игр"},
    "buy_50":   {"games": 50, "stars": 70, "label": "50 игр"},
}

CASINO_SPIN_PACKAGES = {
    "cspin_1":  {"spins": 1,  "stars": 10,  "label": "1 крутка"},
    "cspin_3":  {"spins": 3,  "stars": 30,  "label": "3 крутки"},
    "cspin_10": {"spins": 10, "stars": 100, "label": "10 круток"},
}

CASINO_DICE_PACKAGES = {
    "cdice_1":  {"spins": 1,  "stars": 30,  "label": "1 бросок"},
    "cdice_3":  {"spins": 3,  "stars": 90,  "label": "3 броска"},
    "cdice_10": {"spins": 10, "stars": 300, "label": "10 бросков"},
}

DICE_PRIZES = {1: 0, 2: 10, 3: 20, 4: 40, 5: 50, 6: 60}

# Наши кастомные шансы: 1=40%, 2=30%, 3=15%, 4=8%, 5=5%, 6=2%
def get_dice_result():
    r = random.random()
    if r < 0.40:   return 1
    elif r < 0.70: return 2
    elif r < 0.85: return 3
    elif r < 0.92: return 4
    elif r < 0.97: return 5
    else:          return 6


_DICE_DOTS = {
    1: [(3.0, 3.0)],
    2: [(1.5, 1.5), (4.5, 4.5)],
    3: [(1.5, 1.5), (3.0, 3.0), (4.5, 4.5)],
    4: [(1.5, 1.5), (4.5, 1.5), (1.5, 4.5), (4.5, 4.5)],
    5: [(1.5, 1.5), (4.5, 1.5), (3.0, 3.0), (1.5, 4.5), (4.5, 4.5)],
    6: [(1.5, 1.5), (4.5, 1.5), (1.5, 3.0), (4.5, 3.0), (1.5, 4.5), (4.5, 4.5)],
}


def _load_font(size):
    try:
        return ImageFont.truetype(_FONT_BOLD, size)
    except Exception:
        return ImageFont.load_default()


def _draw_dots(draw, value, x1, y1, x2, y2):
    """Рисует точки кубика в заданной области."""
    w, h = x2 - x1, y2 - y1
    cell_w, cell_h = w / 6.0, h / 6.0
    dot_r = int(min(cell_w, cell_h) * 0.40)
    for (cu, cv) in _DICE_DOTS[value]:
        cx = int(x1 + cu * cell_w)
        cy = int(y1 + cv * cell_h)
        # тень точки
        draw.ellipse([cx-dot_r+2, cy-dot_r+3, cx+dot_r+2, cy+dot_r+3], fill=(0, 0, 0, 40))
        draw.ellipse([cx-dot_r, cy-dot_r, cx+dot_r, cy+dot_r], fill=(35, 38, 45, 255))


def make_dice_image(value: int) -> io.BytesIO:
    """PNG-стикер белого кубика в стиле Telegram."""
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    pad = 28
    radius = 88

    # Тень (3 слоя)
    for d, a in [(10, 35), (6, 50), (3, 60)]:
        sl = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sl)
        sd.rounded_rectangle(
            [pad + d, pad + d, size - pad + d, size - pad + d],
            radius=radius, fill=(80, 95, 120, a),
        )
        img = Image.alpha_composite(img, sl)

    draw = ImageDraw.Draw(img)

    # Основная грань — белая, лёгкий голубоватый оттенок как у Telegram
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(250, 252, 255, 255),
        outline=(195, 205, 220, 255),
        width=5,
    )

    # Блик сверху (как на настоящем кубике Telegram)
    hl = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle(
        [pad + 14, pad + 14, size - pad - 14, pad + size // 3],
        radius=55, fill=(255, 255, 255, 90),
    )
    img = Image.alpha_composite(img, hl)
    draw = ImageDraw.Draw(img)

    # Точки — тёмно-серые как у Telegram
    _draw_dots(draw, value, pad + 28, pad + 28, size - pad - 28, size - pad - 28)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf




# ── SUBSCRIPTION ─────────────────────────────────────────────────────────────

def get_unsubscribed(user_id):
    unsubscribed = []
    for channel in REQUIRED_CHANNELS:
        try:
            member = bot.get_chat_member(channel["id"], user_id)
            if member.status in ("left", "kicked"):
                unsubscribed.append(channel)
        except Exception:
            unsubscribed.append(channel)
    return unsubscribed


def send_subscription_prompt(chat_id, unsubscribed):
    markup = telebot.types.InlineKeyboardMarkup()
    for channel in unsubscribed:
        markup.add(telebot.types.InlineKeyboardButton(text=channel["name"], url=channel["url"]))
    markup.add(telebot.types.InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_subscription"))
    bot.send_message(chat_id, "<b>Для запуска бота подпишитесь на каналы:</b>", reply_markup=markup)


def check_subscriptions(message):
    unsubscribed = get_unsubscribed(message.from_user.id)
    if unsubscribed:
        send_subscription_prompt(message.chat.id, unsubscribed)
        return False
    return True


@bot.callback_query_handler(func=lambda call: call.data == "check_subscription")
def handle_check_subscription(call):
    unsubscribed = get_unsubscribed(call.from_user.id)
    if unsubscribed:
        markup = telebot.types.InlineKeyboardMarkup()
        for channel in unsubscribed:
            markup.add(telebot.types.InlineKeyboardButton(text=channel["name"], url=channel["url"]))
        markup.add(telebot.types.InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_subscription"))
        bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=markup)
        bot.answer_callback_query(call.id, "❌ Вы ещё не подписались на все каналы")
    else:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="✅ <b>Вы подписались на все каналы!</b>\nНапишите /start чтобы начать."
        )
        bot.answer_callback_query(call.id, "✅ Подписка подтверждена!")


# ── DATABASE ─────────────────────────────────────────────────────────────────

def get_conn():
    return psycopg2.connect(DATABASE_URL)


def ensure_player(user):
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO players (telegram_id, username, name)
                VALUES (%s, %s, %s)
                ON CONFLICT (telegram_id) DO UPDATE
                    SET username = EXCLUDED.username,
                        name = EXCLUDED.name
                RETURNING *
                """,
                (user.id, user.username, user.first_name)
            )
            return dict(cur.fetchone())


def get_player(telegram_id):
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM players WHERE telegram_id = %s", (telegram_id,))
            row = cur.fetchone()
            return dict(row) if row else None


def set_player_mode(telegram_id, mode):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE players SET mode = %s WHERE telegram_id = %s", (mode, telegram_id))


def games_in_last_hour(telegram_id):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM game_log WHERE telegram_id = %s AND played_at > NOW() - INTERVAL '1 hour'",
                (telegram_id,)
            )
            return cur.fetchone()[0]


def record_game(telegram_id, cups_delta):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO game_log (telegram_id) VALUES (%s)", (telegram_id,))
            cur.execute("UPDATE players SET cups = cups + %s WHERE telegram_id = %s", (cups_delta, telegram_id))


def update_streak(telegram_id):
    today = date.today()
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT last_day, streak FROM players WHERE telegram_id = %s", (telegram_id,))
            row = cur.fetchone()
            last_day = row["last_day"]
            streak = row["streak"]
            if last_day == today:
                return streak
            streak = streak + 1 if last_day == today - timedelta(days=1) else 1
            cur.execute("UPDATE players SET streak = %s, last_day = %s WHERE telegram_id = %s", (streak, today, telegram_id))
            return streak


# ── CASINO HELPERS ────────────────────────────────────────────────────────────

def get_spin_reward():
    r = random.random()
    if r < 0.40:
        return 0
    elif r < 0.70:
        return random.randint(1, 3)
    elif r < 0.85:
        return random.randint(4, 7)
    elif r < 0.93:
        return random.randint(8, 15)
    elif r < 0.98:
        return random.randint(16, 19)
    else:
        return random.randint(20, 25)


def build_random_menu(spins):
    markup = telebot.types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        telebot.types.InlineKeyboardButton(text="1 крутка = 10⭐",   callback_data="cspin_1"),
        telebot.types.InlineKeyboardButton(text="3 крутки = 30⭐",   callback_data="cspin_3"),
        telebot.types.InlineKeyboardButton(text="10 круток = 100⭐", callback_data="cspin_10"),
    )
    spin_label = f"🎰 Крутить x{spins}" if spins < 100 else "🎰 Крутить x99+"
    markup.add(telebot.types.InlineKeyboardButton(text=spin_label, callback_data="casino_spin"))
    return markup


def build_dice_menu(spins):
    markup = telebot.types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        telebot.types.InlineKeyboardButton(text="1 бросок = 30⭐",   callback_data="cdice_1"),
        telebot.types.InlineKeyboardButton(text="3 броска = 90⭐",   callback_data="cdice_3"),
        telebot.types.InlineKeyboardButton(text="10 бросков = 300⭐", callback_data="cdice_10"),
    )
    spin_label = f"🎲 Бросить x{spins}" if spins < 100 else "🎲 Бросить x99+"
    markup.add(telebot.types.InlineKeyboardButton(text=spin_label, callback_data="casino_dice_spin"))
    return markup


# ── MODE HELPERS ──────────────────────────────────────────────────────────────

def send_mode_selector(chat_id):
    markup = telebot.types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        telebot.types.InlineKeyboardButton(text="🎮 Play",    callback_data="mode_play"),
        telebot.types.InlineKeyboardButton(text="🎰 Casino",  callback_data="mode_casino")
    )
    bot.send_message(chat_id, "<b>Выберите режим:</b>", reply_markup=markup)


def send_play_welcome(chat_id):
    bot.send_message(
        chat_id,
        "🔥 <b>Добро пожаловать в игру!</b>\n\n"
        "🎮 Напиши <b>Играть</b>\n"
        "👤 Напиши <b>Профиль</b>\n"
        "🏆 Напиши <b>Лидеры</b>\n"
        "⚙️ Напиши <b>Настройки</b>\n"
        "⭐ Напиши <b>Купить</b> — купить доп. игру за звёзды"
    )


def send_casino_welcome(chat_id):
    bot.send_message(
        chat_id,
        "🔥 <b>Добро пожаловать в казино!</b>\n\n"
        "🎮 Напиши <b>Играть</b>\n"
        "👤 Напиши <b>Профиль</b>\n"
        "⚙️ Напиши <b>Настройки</b>\n"
        "🍀 Напиши <b>Шансы</b> — шансы на выигрыш"
    )


def get_player_mode(user_id):
    p = get_player(user_id)
    return p["mode"] if p else "play"


# ── MODE CALLBACKS ────────────────────────────────────────────────────────────

@bot.callback_query_handler(func=lambda call: call.data in ("mode_play", "mode_casino"))
def handle_mode_select(call):
    mode = "play" if call.data == "mode_play" else "casino"
    set_player_mode(call.from_user.id, mode)
    bot.delete_message(chat_id=call.message.chat.id, message_id=call.message.message_id)
    bot.answer_callback_query(call.id, f"{'🎮 Play' if mode == 'play' else '🎰 Casino'} режим активирован!")
    if mode == "play":
        send_play_welcome(call.message.chat.id)
    else:
        send_casino_welcome(call.message.chat.id)


# ── SETTINGS CALLBACKS ────────────────────────────────────────────────────────

def build_settings_markup(player):
    markup = telebot.types.InlineKeyboardMarkup(row_width=2)
    current_mode = player.get("mode", "play")
    mode_label = "🎰 Сменить на Casino" if current_mode == "play" else "🎮 Сменить на Play"
    markup.add(telebot.types.InlineKeyboardButton(text=mode_label, callback_data="settings_toggle_mode"))
    markup.add(telebot.types.InlineKeyboardButton(text="📊 Моя статистика", callback_data="settings_stats"))
    markup.add(telebot.types.InlineKeyboardButton(text="🏆 Моё место в топе", callback_data="settings_rank"))
    markup.add(telebot.types.InlineKeyboardButton(text="❌ Закрыть", callback_data="settings_close"))
    return markup


@bot.callback_query_handler(func=lambda call: call.data == "settings_toggle_mode")
def handle_settings_toggle_mode(call):
    player = get_player(call.from_user.id)
    new_mode = "casino" if player["mode"] == "play" else "play"
    set_player_mode(call.from_user.id, new_mode)
    player["mode"] = new_mode
    bot.edit_message_reply_markup(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=build_settings_markup(player)
    )
    label = "🎰 Casino" if new_mode == "casino" else "🎮 Play"
    bot.answer_callback_query(call.id, f"Режим переключён на {label}!")
    if new_mode == "play":
        send_play_welcome(call.message.chat.id)
    else:
        send_casino_welcome(call.message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data == "settings_stats")
def handle_settings_stats(call):
    player = get_player(call.from_user.id)
    days = (datetime.now() - player["started_at"]).days
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM game_log WHERE telegram_id = %s", (player["telegram_id"],))
            total_games = cur.fetchone()[0]
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.message.chat.id,
        f"📊 <b>Ваша статистика:</b>\n\n"
        f"🏆 Кубков: <b>{player['cups']}</b>\n"
        f"🎮 Всего игр: <b>{total_games}</b>\n"
        f"🔥 Серия дней: <b>{player['streak']}</b>\n"
        f"⭐ Доп. игр: <b>{player['bonus_games']}</b>\n"
        f"📅 В игре: <b>{days} дн.</b>"
    )


@bot.callback_query_handler(func=lambda call: call.data == "settings_rank")
def handle_settings_rank(call):
    uid = call.from_user.id
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM players WHERE cups > (SELECT cups FROM players WHERE telegram_id = %s)", (uid,))
            rank = cur.fetchone()[0] + 1
    bot.answer_callback_query(call.id)
    bot.send_message(call.message.chat.id, f"🏆 Ваше место в таблице лидеров: <b>#{rank}</b>")


@bot.callback_query_handler(func=lambda call: call.data == "settings_close")
def handle_settings_close(call):
    bot.delete_message(chat_id=call.message.chat.id, message_id=call.message.message_id)
    bot.answer_callback_query(call.id)


# ── CASINO CALLBACKS ──────────────────────────────────────────────────────────

@bot.callback_query_handler(func=lambda call: call.data == "casino_random")
def handle_casino_random(call):
    player = get_player(call.from_user.id)
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.message.chat.id,
        "<b>Купить крутки \"Рандом\":</b>",
        reply_markup=build_random_menu(player["casino_spins"])
    )


@bot.callback_query_handler(func=lambda call: call.data == "casino_dice")
def handle_casino_dice(call):
    player = get_player(call.from_user.id)
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.message.chat.id,
        "<b>Купить броски \"Кубики\":</b>",
        reply_markup=build_dice_menu(player["casino_dice_spins"])
    )


@bot.callback_query_handler(func=lambda call: call.data in CASINO_DICE_PACKAGES)
def handle_buy_dice_spins(call):
    pkg = CASINO_DICE_PACKAGES[call.data]
    bot.answer_callback_query(call.id)
    bot.send_invoice(
        chat_id=call.message.chat.id,
        title=f"🎲 {pkg['label']}",
        description=f"{pkg['label']} для режима Кубики",
        invoice_payload=call.data,
        provider_token="",
        currency="XTR",
        prices=[telebot.types.LabeledPrice(label=pkg["label"], amount=pkg["stars"])]
    )


@bot.callback_query_handler(func=lambda call: call.data == "casino_dice_spin")
def handle_do_dice_spin(call):
    uid = call.from_user.id
    player = get_player(uid)
    if player["casino_dice_spins"] <= 0:
        bot.answer_callback_query(call.id, "❌ У вас нет бросков! Купите броски.", show_alert=True)
        return

    bot.answer_callback_query(call.id)

    # Наш результат по кастомным шансам (1=40%, 2=30%, 3=15%, 4=8%, 5=5%, 6=2%)
    dice_value = get_dice_result()
    reward = DICE_PRIZES[dice_value]

    # Отправляем стикер — белый кубик в стиле Telegram (PNG 512x512 с прозрачностью)
    sticker_buf = make_dice_image(dice_value)
    bot.send_sticker(call.message.chat.id, sticker_buf)

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE players SET casino_dice_spins = casino_dice_spins - 1, casino_stars = casino_stars + %s, casino_total_spins = casino_total_spins + 1 WHERE telegram_id = %s",
                (reward, uid)
            )

    if reward == 0:
        prize_text = "😔 <b>Вы получаете: +0⭐</b>\nНичего не выпало, попробуй ещё раз!"
    else:
        prize_text = f"🎉 <b>Вы получаете: +{reward}⭐</b>"

    bot.send_message(
        call.message.chat.id,
        f"🎲 <b>Вам выпало: {dice_value}</b>\n\n"
        f"{prize_text}\n\n"
        f"⭐ <b>Баланс:</b> {player['casino_stars']}⭐\n"
        f"🎲 <b>Осталось бросков:</b> {player['casino_dice_spins']}"
    )

    bot.send_message(
        call.message.chat.id,
        "<b>Купить броски \"Кубики\":</b>",
        reply_markup=build_dice_menu(player["casino_dice_spins"])
    )


@bot.callback_query_handler(func=lambda call: call.data in CASINO_SPIN_PACKAGES)
def handle_buy_spins(call):
    pkg = CASINO_SPIN_PACKAGES[call.data]
    bot.answer_callback_query(call.id)
    bot.send_invoice(
        chat_id=call.message.chat.id,
        title=f"🎰 {pkg['label']}",
        description=f"{pkg['label']} для режима Рандом",
        invoice_payload=call.data,
        provider_token="",
        currency="XTR",
        prices=[telebot.types.LabeledPrice(label=pkg["label"], amount=pkg["stars"])]
    )


@bot.callback_query_handler(func=lambda call: call.data == "casino_spin")
def handle_do_spin(call):
    uid = call.from_user.id
    player = get_player(uid)
    if player["casino_spins"] <= 0:
        bot.answer_callback_query(call.id, "❌ У вас нет круток! Купите крутки.", show_alert=True)
        return

    reward = get_spin_reward()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE players SET casino_spins = casino_spins - 1, casino_stars = casino_stars + %s, casino_total_spins = casino_total_spins + 1 WHERE telegram_id = %s",
                (reward, uid)
            )

    player = get_player(uid)
    bot.answer_callback_query(call.id)

    if reward == 0:
        result_text = "😔 <b>Вы получаете +0⭐</b>\nНичего не выпало, попробуй ещё раз!"
    else:
        result_text = f"🎉 <b>Вы получаете +{reward}⭐</b>"

    bot.send_message(
        call.message.chat.id,
        f"{result_text}\n\n"
        f"⭐ <b>Баланс:</b> {player['casino_stars']}⭐\n"
        f"🎰 <b>Осталось круток:</b> {player['casino_spins']}"
    )

    bot.send_message(
        call.message.chat.id,
        "<b>Купить крутки \"Рандом\":</b>",
        reply_markup=build_random_menu(player["casino_spins"])
    )


@bot.callback_query_handler(func=lambda call: call.data == "casino_withdraw")
def handle_casino_withdraw(call):
    bot.answer_callback_query(call.id)
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton(text="💸 Вывести", callback_data="casino_do_withdraw"))
    bot.send_message(
        call.message.chat.id,
        "💰 <b>Вывести Telegram Stars:</b>\n\nМожно только от <b>500⭐</b>",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == "casino_do_withdraw")
def handle_casino_do_withdraw(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "✏️ <b>Введите число</b> (от 500 до 10000):")
    bot.register_next_step_handler(msg, process_withdrawal, call.from_user)


def process_withdrawal(message, user):
    text = message.text.strip() if message.text else ""
    try:
        amount = int(text)
    except ValueError:
        bot.send_message(message.chat.id, "❌ Введите корректное число.")
        return

    if amount < 500 or amount > 10000:
        bot.send_message(message.chat.id, "❌ Сумма должна быть от <b>500</b> до <b>10000</b>⭐.")
        return

    player = get_player(user.id)
    if player["casino_stars"] < amount:
        bot.send_message(message.chat.id, "❌ <b>Недостаточно средств на балансе.</b>")
        return

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE players SET casino_stars = casino_stars - %s WHERE telegram_id = %s",
                (amount, user.id)
            )

    username = user.username or user.first_name

    bot.send_message(
        message.chat.id,
        "✅ <b>Вывод отправлен!</b>\n\n"
        "Звёзды будут доставлены через <b>31 день</b>.\n"
        "Спасибо за использование <b>RLuckyPlay</b>!"
    )

    try:
        uname_display = f"@{user.username}" if user.username else user.first_name
        bot.send_message(
            ADMIN_CHAT_ID,
            f"❗ <b>Новый вывод</b>\n\n"
            f"{uname_display}\n"
            f"Вывод: <b>{amount}⭐</b>"
        )
    except Exception:
        pass


# ── HANDLERS ──────────────────────────────────────────────────────────────────

# СТАРТ
@bot.message_handler(commands=['start'])
def start(message):
    if not check_subscriptions(message):
        return
    ensure_player(message.from_user)
    send_mode_selector(message.chat.id)


# НАСТРОЙКИ
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "настройки")
def settings(message):
    if not check_subscriptions(message):
        return
    player = get_player(message.from_user.id)
    if not player:
        ensure_player(message.from_user)
        player = get_player(message.from_user.id)
    mode_label = "🎮 Play" if player["mode"] == "play" else "🎰 Casino"
    bot.send_message(
        message.chat.id,
        f"⚙️ <b>Настройки</b>\n\nТекущий режим: <b>{mode_label}</b>",
        reply_markup=build_settings_markup(player)
    )


# ИГРАТЬ — роутинг по режиму
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "играть")
def play_router(message):
    if not check_subscriptions(message):
        return
    ensure_player(message.from_user)
    mode = get_player_mode(message.from_user.id)
    if mode == "play":
        play_mode(message)
    else:
        casino_play_menu(message)


def play_mode(message):
    uid = message.from_user.id
    count = games_in_last_hour(uid)
    if count >= 3:
        player = get_player(uid)
        if player["bonus_games"] > 0:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("UPDATE players SET bonus_games = bonus_games - 1 WHERE telegram_id = %s", (uid,))
            bot.send_message(message.chat.id, "⭐ <b>Использована купленная игра!</b>")
        else:
            bot.send_message(
                message.chat.id,
                "❌ <b>Игры закончились!</b>\n"
                "⏳ Подожди 1 час или напиши <b>Купить</b> чтобы купить доп. игру"
            )
            return

    win = random.choice([True, False])
    if win:
        cups = random.randint(1, 8)
        result_text = f"🏆 <b>Победа!</b>\n➕ +{cups} кубков"
    else:
        cups = random.randint(1, 5)
        result_text = f"💀 <b>Поражение!</b>\n➖ -{cups} кубков"
        cups = -cups

    record_game(uid, cups)
    player = get_player(uid)
    bot.send_message(message.chat.id, f"{result_text}\n\n🏅 <b>Всего кубков:</b> {player['cups']}")


def casino_play_menu(message):
    markup = telebot.types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        telebot.types.InlineKeyboardButton(text="🔥Рандом🔥", callback_data="casino_random"),
        telebot.types.InlineKeyboardButton(text="🎲Кубики🎲", callback_data="casino_dice"),
    )
    bot.send_message(message.chat.id, "🎰 <b>Выберите игру:</b>", reply_markup=markup)


# ПРОФИЛЬ — роутинг по режиму
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "профиль")
def profile_router(message):
    if not check_subscriptions(message):
        return
    ensure_player(message.from_user)
    mode = get_player_mode(message.from_user.id)
    if mode == "play":
        play_profile(message)
    else:
        casino_profile(message)


def play_profile(message):
    uid = message.from_user.id
    streak = update_streak(uid)
    player = get_player(uid)
    username = message.from_user.username
    link = f"<a href='https://t.me/{username}'>{player['name']}</a>" if username else f"<b>{player['name']}</b>"
    days = (datetime.now() - player["started_at"]).days
    bot.send_message(
        message.chat.id,
        f"👤 <b>Профиль игрока</b>\n\n"
        f"{link}\n\n"
        f"🏆 <b>Кубки:</b> {player['cups']}\n"
        f"🔥 <b>Серия дней:</b> {streak}\n"
        f"⭐ <b>Доп. игры:</b> {player['bonus_games']}\n"
        f"📅 <b>Играет с:</b> {player['started_at'].strftime('%d.%m.%Y')}\n"
        f"⏳ <b>Всего дней:</b> {days}"
    )


def casino_profile(message):
    player = get_player(message.from_user.id)
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton(text="💸 Вывод", callback_data="casino_withdraw"))
    bot.send_message(
        message.chat.id,
        f"👤 <b>Казино — Профиль</b>\n\n"
        f"⭐ <b>Баланс:</b> {player['casino_stars']}⭐\n"
        f"🏆 <b>Всего прокруток:</b> {player['casino_total_spins']}",
        reply_markup=markup
    )


# КУПИТЬ (только Play)
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "купить")
def buy_game(message):
    if not check_subscriptions(message):
        return
    if get_player_mode(message.from_user.id) != "play":
        bot.send_message(message.chat.id, "🎰 Вы в режиме <b>Casino</b>.\n⚙️ Напишите <b>Настройки</b> чтобы сменить режим.")
        return
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton(text="1 Игра = 2⭐",   callback_data="buy_1"))
    markup.add(telebot.types.InlineKeyboardButton(text="15 Игр = 20⭐",  callback_data="buy_15"))
    markup.add(telebot.types.InlineKeyboardButton(text="50 Игр = 70⭐",  callback_data="buy_50"))
    bot.send_message(message.chat.id, "🛒 <b>Выберите количество игр:</b>", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data in SHOP_PACKAGES)
def handle_buy_package(call):
    pkg = SHOP_PACKAGES[call.data]
    bot.answer_callback_query(call.id)
    bot.send_invoice(
        chat_id=call.message.chat.id,
        title=f"🎮 {pkg['label']}",
        description=f"{pkg['label']} для игры в боте",
        invoice_payload=call.data,
        provider_token="",
        currency="XTR",
        prices=[telebot.types.LabeledPrice(label=pkg["label"], amount=pkg["stars"])]
    )


# ПОДТВЕРЖДЕНИЕ ОПЛАТЫ
@bot.pre_checkout_query_handler(func=lambda query: True)
def checkout(pre_checkout_query):
    bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


# УСПЕШНАЯ ОПЛАТА
@bot.message_handler(content_types=['successful_payment'])
def success(message):
    payload = message.successful_payment.invoice_payload
    uid = message.from_user.id

    if payload in SHOP_PACKAGES:
        pkg = SHOP_PACKAGES[payload]
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE players SET bonus_games = bonus_games + %s WHERE telegram_id = %s", (pkg["games"], uid))
        player = get_player(uid)
        bot.send_message(
            message.chat.id,
            f"✅ <b>Оплата прошла!</b>\n\n"
            f"🎮 Добавлено игр: <b>+{pkg['games']}</b>\n"
            f"🃏 Доступно доп. игр: <b>{player['bonus_games']}</b>"
        )

    elif payload in CASINO_SPIN_PACKAGES:
        pkg = CASINO_SPIN_PACKAGES[payload]
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE players SET casino_spins = casino_spins + %s WHERE telegram_id = %s", (pkg["spins"], uid))
        player = get_player(uid)
        bot.send_message(
            message.chat.id,
            f"✅ <b>Оплата прошла!</b>\n\n"
            f"🎰 Добавлено круток: <b>+{pkg['spins']}</b>\n"
            f"🎰 Доступно круток: <b>{player['casino_spins']}</b>",
            reply_markup=build_random_menu(player["casino_spins"])
        )

    elif payload in CASINO_DICE_PACKAGES:
        pkg = CASINO_DICE_PACKAGES[payload]
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE players SET casino_dice_spins = casino_dice_spins + %s WHERE telegram_id = %s", (pkg["spins"], uid))
        player = get_player(uid)
        bot.send_message(
            message.chat.id,
            f"✅ <b>Оплата прошла!</b>\n\n"
            f"🎲 Добавлено бросков: <b>+{pkg['spins']}</b>\n"
            f"🎲 Доступно бросков: <b>{player['casino_dice_spins']}</b>",
            reply_markup=build_dice_menu(player["casino_dice_spins"])
        )

    else:
        bot.send_message(message.chat.id, "✅ Оплата прошла!")


# ШАНСЫ (только Casino)
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "шансы")
def chances(message):
    if not check_subscriptions(message):
        return
    ensure_player(message.from_user)
    if get_player_mode(message.from_user.id) != "casino":
        bot.send_message(message.chat.id, "🎮 Вы в режиме <b>Play</b>.\n⚙️ Напишите <b>Настройки</b> чтобы сменить режим.")
        return

    bot.send_message(
        message.chat.id,
        "🍀 <b>ШАНСЫ НА ВЫИГРЫШ</b>\n\n"

        "━━━━━━━━━━━━━━━━━━━━\n"
        "🔥 <b>Режим Рандом</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "💀 <b>0⭐</b> — <b>40%</b>\n"
        "🟡 <b>1–3⭐</b> — <b>30%</b>\n"
        "🟠 <b>4–7⭐</b> — <b>15%</b>\n"
        "🔴 <b>8–15⭐</b> — <b>8%</b>\n"
        "🟣 <b>16–19⭐</b> — <b>5%</b>\n"
        "💎 <b>20–25⭐</b> — <b>2%</b>\n\n"

        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎲 <b>Режим Кубики</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "💀 Выпало <b>1</b> → <b>0⭐</b> — <b>40%</b>\n"
        "🟡 Выпало <b>2</b> → <b>10⭐</b> — <b>30%</b>\n"
        "🟠 Выпало <b>3</b> → <b>20⭐</b> — <b>15%</b>\n"
        "🔴 Выпало <b>4</b> → <b>40⭐</b> — <b>8%</b>\n"
        "🟣 Выпало <b>5</b> → <b>50⭐</b> — <b>5%</b>\n"
        "💎 Выпало <b>6</b> → <b>60⭐</b> — <b>2%</b>\n\n"

        "🍀 <i>Удачи в игре!</i>"
    )


# ЛИДЕРЫ (только Play)
@bot.message_handler(func=lambda m: m.text and m.text.lower() == "лидеры")
def leaders(message):
    if not check_subscriptions(message):
        return
    if get_player_mode(message.from_user.id) != "play":
        bot.send_message(message.chat.id, "🎰 Вы в режиме <b>Casino</b>.\n⚙️ Напишите <b>Настройки</b> чтобы сменить режим.")
        return
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT username, name, cups FROM players ORDER BY cups DESC LIMIT 10")
            rows = cur.fetchall()

    if not rows:
        bot.send_message(message.chat.id, "❌ Нет игроков")
        return

    text = "🏆 <b>ЛИДЕРЫ</b>\n\n"
    for i, row in enumerate(rows, 1):
        if row["username"]:
            uname, uname_display = row["username"], row["name"]
            name = f"<a href='https://t.me/{uname}'>{uname_display}</a>"
        else:
            name = f"<b>{row['name']}</b>"
        text += f"{i}. {name} — 🏅 <b>{row['cups']}</b>\n"

    bot.send_message(message.chat.id, text)


# ── SELF-PING (только для Replit dev) ─────────────────────────────────────────

def run_self_ping():
    """Пингует сам себя каждые 4 минуты чтобы Replit не усыплял бота."""
    time.sleep(30)
    port = int(os.environ.get("PORT", 6000))
    external = os.environ.get("REPLIT_DEV_DOMAIN")
    urls = []
    if external:
        urls.append(f"https://{external}/")
    urls.append(f"http://localhost:{port}/")
    while True:
        for url in urls:
            try:
                urllib.request.urlopen(url, timeout=10)
                break
            except Exception:
                pass
        time.sleep(240)

threading.Thread(target=run_self_ping, daemon=True).start()

# ── START POLLING WITH AUTO-RESTART ───────────────────────────────────────────

print("Bot started...")
while True:
    try:
        bot.polling(none_stop=True, timeout=60, long_polling_timeout=60)
    except Exception as e:
        print(f"Polling error: {e}. Restarting in 5 seconds...")
        time.sleep(5)
