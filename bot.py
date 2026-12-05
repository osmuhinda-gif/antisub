import asyncio
import os
from datetime import datetime, timezone, timedelta
import aiosqlite
from aiohttp import web, ClientSession
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("RENDER_EXTERNAL_URL", "https://example.com")
PORT = int(os.getenv("PORT", 8080))
DB_PATH = "subscriptions.db"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

HTML_PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>AntiSub</title>
    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <style>
        :root {
            --bg: var(--tg-theme-bg-color, #ffffff);
            --secondary-bg: var(--tg-theme-secondary-bg-color, #f4f4f5);
            --text: var(--tg-theme-text-color, #18181b);
            --hint: var(--tg-theme-hint-color, #71717a);
            --btn: var(--tg-theme-button-color, #2563eb);
            --btn-text: var(--tg-theme-button-text-color, #ffffff);
        }
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
        body { background: var(--bg); color: var(--text); margin: 0; padding: 16px; }
        .card-summary {
            background: linear-gradient(135deg, var(--btn), #4f46e5);
            color: #fff; padding: 20px; border-radius: 16px; margin-bottom: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }
        .card-summary h2 { margin: 0; font-size: 32px; }
        .card-summary p { margin: 4px 0 0; opacity: 0.85; font-size: 14px; }
        .share-btn {
            margin-top: 14px; width: 100%; background: rgba(255,255,255,0.2);
            color: #fff; border: 1px solid rgba(255,255,255,0.35);
            padding: 10px; border-radius: 10px; font-size: 14px; font-weight: 600; cursor: pointer;
        }
        .saved-card {
            background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.3);
            color: #059669; padding: 12px 16px; border-radius: 14px; margin-bottom: 16px;
            display: flex; justify-content: space-between; align-items: center; font-size: 14px; font-weight: 600;
        }
        .quick-scroll {
            display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 12px;
            -webkit-overflow-scrolling: touch;
        }
        .quick-scroll::-webkit-scrollbar { display: none; }
        .chip {
            background: var(--secondary-bg); color: var(--text); border: 1px solid rgba(128,128,128,0.2);
            padding: 7px 12px; border-radius: 20px; font-size: 13px; white-space: nowrap; cursor: pointer;
        }
        .form-box {
            background: var(--secondary-bg); padding: 14px; border-radius: 14px;
            margin-bottom: 20px; display: flex; flex-direction: column; gap: 10px;
        }
        input {
            width: 100%; padding: 12px; border-radius: 10px;
            border: 1px solid rgba(128,128,128,0.2); background: var(--bg);
            color: var(--text); font-size: 15px;
        }
        .row { display: flex; gap: 10px; }
        .checkbox-row { display: flex; align-items: center; gap: 8px; font-size: 14px; color: var(--hint); }
        .checkbox-row input { width: auto; }
        button.primary {
            background: var(--btn); color: var(--btn-text); border: none;
            padding: 13px; border-radius: 10px; font-size: 15px; font-weight: 600; cursor: pointer;
        }
        .sub-list { display: flex; flex-direction: column; gap: 10px; }
        .sub-item {
            background: var(--secondary-bg); padding: 14px; border-radius: 12px;
            display: flex; flex-direction: column; gap: 10px;
        }
        .sub-info h4 { margin: 0 0 4px; font-size: 16px; display: flex; align-items: center; gap: 6px; }
        .sub-info span { font-size: 13px; color: var(--hint); }
        .badge-trial { background: #ef4444; color: #fff; font-size: 10px; padding: 2px 6px; border-radius: 6px; font-weight: bold; }
        .price { font-weight: 700; font-size: 16px; }
        .del-btn {
            background: rgba(239, 68, 68, 0.15); color: #ef4444; border: none;
            width: 30px; height: 30px; border-radius: 8px; cursor: pointer; font-weight: bold;
        }
    </style>
</head>
<body>
    <div class="card-summary">
        <p>Расходы на подписки в месяц</p>
        <h2 id="totalMonth">0 ₽</h2>
        <p id="totalYear">В год: 0 ₽</p>
        <button class="share-btn" onclick="shareStats()">📤 Поделиться результатом с друзьями</button>
    </div>

    <div class="saved-card">
        <span>💰 Сэкономлено за год:</span>
        <span id="savedTotal">0 ₽</span>
    </div>

    <div style="font-size: 12px; color: var(--hint); margin-bottom: 6px;">Быстрый выбор сервиса:</div>
    <div class="quick-scroll" id="quickChips"></div>

    <div class="form-box">
        <input type="text" id="name" placeholder="Название (например: Яндекс Плюс)">
        <div class="row">
            <input type="number" id="price" placeholder="Цена (₽)">
            <div style="width: 100%;">
                <input type="number" id="day" min="1" max="31" placeholder="День списания">
                <div style="font-size: 11px; color: var(--hint); margin-top: 4px; padding-left: 4px;">число месяца (1–31)</div>
            </div>
        </div>
        <label class="checkbox-row">
            <input type="checkbox" id="isTrial">
            Это пробный период (напомнить жестче!)
        </label>
        <button class="primary" onclick="addSubscription()">+ Добавить подписку</button>
    </div>

    <h3 style="margin: 0 0 12px; font-size: 17px;">Мои активные подписки</h3>
    <div class="sub-list" id="subList"></div>

    <script>
        var botUsername = "__BOT_USERNAME__";
        var userId = 123456789;
        var currentYearSum = 0;

        try {
            if (window.Telegram && window.Telegram.WebApp) {
                window.Telegram.WebApp.expand();
                if (window.Telegram.WebApp.initDataUnsafe && window.Telegram.WebApp.initDataUnsafe.user) {
                    userId = window.Telegram.WebApp.initDataUnsafe.user.id;
                }
            }
        } catch (e) {}

        var presets = [
            { name: 'Яндекс Плюс', price: 399 },
            { name: 'Telegram Premium', price: 299 },
            { name: 'Кинопоиск', price: 399 },
            { name: 'VK Музыка', price: 199 },
            { name: 'СберПрайм', price: 299 },
            { name: 'Т-Банк Pro', price: 299 },
            { name: 'Ozon Premium', price: 199 },
            { name: 'Иви', price: 399 },
            { name: 'Okko', price: 399 },
            { name: 'Wink', price: 299 },
            { name: 'МТС Premium', price: 249 },
            { name: 'START', price: 499 },
            { name: 'PREMIER', price: 299 },
            { name: 'Литрес', price: 399 },
            { name: 'Авито', price: 500 },
            { name: 'Spotify', price: 250 },
            { name: 'iCloud+', price: 149 },
            { name: 'YouTube Premium', price: 350 }
        ];

        function renderChips() {
            var box = document.getElementById('quickChips');
            var html = '';
            for (var i = 0; i < presets.length; i++) {
                html += '<button class="chip" onclick="fillPreset(' + i + ')">+ ' + presets[i].name + ' · ' + presets[i].price + ' ₽</button>';
            }
            box.innerHTML = html;
        }

        function fillPreset(idx) {
            document.getElementById('name').value = presets[idx].name;
            document.getElementById('price').value = presets[idx].price;
            document.getElementById('day').focus();
        }

        function getManageUrl(name) {
            var n = name.toLowerCase();
            if (n.indexOf('яндекс') !== -1 || n.indexOf('yandex') !== -1 || n.indexOf('плюс') !== -1) return 'https://' + 'plus.yandex.ru' + '/my';
            if (n.indexOf('кинопоиск') !== -1) return 'https://' + 'www.kinopoisk.ru' + '/myplus/';
            if (n.indexOf('телеграм') !== -1 || n.indexOf('telegram') !== -1) return 'https://' + 't.me' + '/PremiumBot';
            if (n.indexOf('вк') !== -1 || n.indexOf('vk') !== -1) return 'https://' + 'vk.com' + '/settings?act=payments';
            if (n.indexOf('сбер') !== -1 || n.indexOf('прайм') !== -1) return 'https://' + 'sberbank.com' + '/sberprime';
            if (n.indexOf('тинькофф') !== -1 || n.indexOf('т-банк') !== -1 || n.indexOf('pro') !== -1) return 'https://' + 'www.tbank.ru' + '/pro/';
            if (n.indexOf('озон') !== -1 || n.indexOf('ozon') !== -1) return 'https://' + 'www.ozon.ru' + '/my/premium';
            if (n.indexOf('иви') !== -1 || n.indexOf('ivi') !== -1) return 'https://' + 'www.ivi.ru' + '/profile/subscriptions';
            if (n.indexOf('окко') !== -1 || n.indexOf('okko') !== -1) return 'https://' + 'okko.tv' + '/settings/subscriptions';
            if (n.indexOf('wink') !== -1 || n.indexOf('винк') !== -1) return 'https://' + 'wink.ru' + '/profile/subscriptions';
            if (n.indexOf('мтс') !== -1 || n.indexOf('mts') !== -1) return 'https://' + 'premium.mts.ru' + '/';
            if (n.indexOf('старт') !== -1 || n.indexOf('start') !== -1) return 'https://' + 'start.ru' + '/settings';
            if (n.indexOf('премьер') !== -1 || n.indexOf('premier') !== -1) return 'https://' + 'premier.one' + '/me/subscriptions';
            if (n.indexOf('литрес') !== -1 || n.indexOf('litres') !== -1) return 'https://' + 'www.litres.ru' + '/pages/my_subscriptions/';
            if (n.indexOf('авито') !== -1 || n.indexOf('avito') !== -1) return 'https://' + 'www.avito.ru' + '/profile/pro';
            if (n.indexOf('spotify') !== -1 || n.indexOf('спотифай') !== -1) return 'https://' + 'spotify.com' + '/account/overview/';
            if (n.indexOf('apple') !== -1 || n.indexOf('эпл') !== -1 || n.indexOf('icloud') !== -1) return 'https://' + 'apple.com' + '/account/subscriptions';
            if (n.indexOf('google') !== -1 || n.indexOf('гугл') !== -1 || n.indexOf('youtube') !== -1 || n.indexOf('ютуб') !== -1) return 'https://' + 'google.com' + '/store/account/subscriptions';
            return 'https://' + 'ya.ru' + '/search/?text=' + encodeURIComponent('как отключить подписку ' + name);
        }
                function manageSubscription(btn) {
            var name = btn.getAttribute('data-name') || '';
            var url = getManageUrl(name);
            if (window.Telegram && window.Telegram.WebApp) {
                if (url.indexOf('https://' + 't.me') === 0) {
                    window.Telegram.WebApp.openTelegramLink(url);
                } else {
                    window.Telegram.WebApp.openLink(url);
                }
            } else {
                window.open(url, '_blank');
            }
        }

        function shareStats() {
            var shareText = 'Оказывается, я трачу на подписки ' + currentYearSum.toLocaleString('ru-RU') + ' ₽ в год 😱 А сколько сливаешь ты? Посчитай за 30 секунд:';
            var botLink = 'https://' + 't.me' + '/' + botUsername;
            var shareUrl = 'https://' + 't.me' + '/share/url?url=' + encodeURIComponent(botLink) + '&text=' + encodeURIComponent(shareText);
            if (window.Telegram && window.Telegram.WebApp) {
                window.Telegram.WebApp.openTelegramLink(shareUrl);
            } else {
                window.open(shareUrl, '_blank');
            }
        }

        async function loadSubscriptions() {
            try {
                var res = await fetch('/api/subs?user_id=' + userId);
                var data = await res.json();
                var list = document.getElementById('subList');
                list.innerHTML = '';
                var monthSum = 0;

                if (!data.subscriptions || data.subscriptions.length === 0) {
                    list.innerHTML = '<p style="color: var(--hint); text-align: center;">Пока нет добавленных подписок</p>';
                } else {
                    for (var i = 0; i < data.subscriptions.length; i++) {
                        var sub = data.subscriptions[i];
                        monthSum += sub.price;
                        var badge = sub.is_trial ? '<span class="badge-trial">ПРОБНЫЙ</span>' : '';
                        var cleanName = sub.name.replace(/"/g, '');
                        list.innerHTML += '<div class="sub-item"><div style="display: flex; justify-content: space-between; align-items: center;"><div class="sub-info"><h4>' + sub.name + ' ' + badge + '</h4><span>Списание ' + sub.billing_day + '-го числа</span></div><span class="price">' + sub.price + ' ₽</span></div><div style="display: flex; justify-content: flex-end; align-items: center; gap: 8px; border-top: 1px solid rgba(128,128,128,0.12); padding-top: 8px;"><button data-name="' + cleanName + '" onclick="manageSubscription(this)" style="background: rgba(37, 99, 235, 0.12); color: var(--btn); border: none; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;">Управлять ↗</button><button class="del-btn" onclick="deleteSubscription(' + sub.id + ', ' + sub.price + ')">✕</button></div></div>';
                    }
                }
                currentYearSum = monthSum * 12;
                document.getElementById('totalMonth').innerText = monthSum.toLocaleString('ru-RU') + ' ₽';
                document.getElementById('totalYear').innerText = 'В год уходит: ' + currentYearSum.toLocaleString('ru-RU') + ' ₽';
                document.getElementById('savedTotal').innerText = (data.saved_year || 0).toLocaleString('ru-RU') + ' ₽';
            } catch (err) {
                alert('Ошибка загрузки: ' + err.message);
            }
        }

        async function addSubscription() {
            var name = document.getElementById('name').value.trim();
            var price = parseFloat(document.getElementById('price').value);
            var billing_day = parseInt(document.getElementById('day').value);
            var is_trial = document.getElementById('isTrial').checked ? 1 : 0;

            if (!name || isNaN(price) || isNaN(billing_day) || billing_day < 1 || billing_day > 31) {
                alert('Заполните название, цену и день списания (от 1 до 31)');
                return;
            }

            try {
                var res = await fetch('/api/subs', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: userId, name: name, price: price, billing_day: billing_day, is_trial: is_trial })
                });
                if (!res.ok) {
                    alert('Сервер вернул ошибку: ' + res.status);
                    return;
                }
                document.getElementById('name').value = '';
                document.getElementById('price').value = '';
                document.getElementById('day').value = '';
                document.getElementById('isTrial').checked = false;
                loadSubscriptions();
            } catch (err) {
                alert('Ошибка при сохранении: ' + err.message);
            }
        }

        async function deleteSubscription(id, price) {
            var countAsSaved = confirm('Вы отключили эту подписку? Добавить ' + (price * 12) + ' ₽/год в копилку экономии?');
            await fetch('/api/subs/' + id + '?user_id=' + userId + '&saved=' + (countAsSaved ? price : 0), { method: 'DELETE' });
            loadSubscriptions();
        }

        renderChips();
        loadSubscriptions();
    </script>
</body>
</html>"""

BOT_USERNAME_CACHE = "antisub_app_bot"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("CREATE TABLE IF NOT EXISTS subscriptions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, price REAL NOT NULL, billing_day INTEGER NOT NULL, is_trial INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS savings (user_id INTEGER PRIMARY KEY, saved_month REAL DEFAULT 0)")
        await db.commit()

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Мои подписки", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n\n"
        "Знаешь, сколько денег тихо утекает с карты на забытые подписки и пробные периоды за год? Обычно от 15 000 до 40 000 ₽ 💸\n\n"
        "Я помогу взять все автосписания под жесткий контроль:\n"
        "• покажу реальную сумму трат в месяц и год\n"
        "• напомню отключить пробный период до списания\n"
        "• помогу навести порядок в регулярных платежах\n\n"
        "Жми кнопку ниже и проверь свои подписки за 30 секунд 👇",
        reply_markup=kb
    )

async def index_handler(request):
    page = HTML_PAGE.replace("__BOT_USERNAME__", BOT_USERNAME_CACHE)
    return web.Response(text=page, content_type="text/html")

async def get_subs(request):
    user_id = int(request.query.get("user_id", 0))
    if not user_id:
        return web.json_response({"error": "No user_id"}, status=400)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM subscriptions WHERE user_id = ? ORDER BY billing_day ASC", (user_id,))
        rows = await cursor.fetchall()
        subs = [dict(row) for row in rows]
        s_cursor = await db.execute("SELECT saved_month FROM savings WHERE user_id = ?", (user_id,))
        s_row = await s_cursor.fetchone()
        saved_month = s_row[0] if s_row else 0
    return web.json_response({"subscriptions": subs, "saved_year": saved_month * 12})

async def add_sub(request):
    data = await request.json()
    user_id = int(data["user_id"])
    name = data["name"]
    price = float(data["price"])
    billing_day = int(data["billing_day"])
    is_trial = int(data.get("is_trial", 0))

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) VALUES (?, ?, ?, ?, ?)",
            (user_id, name, price, billing_day, is_trial)
        )
        await db.commit()

    msk_now = datetime.now(timezone(timedelta(hours=3)))
    tomorrow_day = (msk_now + timedelta(days=1)).day
    if billing_day == tomorrow_day:
        prefix = "⚠️ ЗАВТРА ЗАКАНЧИВАЕТСЯ ПРОБНЫЙ ПЕРИОД!" if is_trial else "🔔 Напоминание о списании"
        try:
            await bot.send_message(
                user_id,
                f"{prefix}\n\nЗавтра ({tomorrow_day}-го числа) спишется {price} ₽ за **{name}**.",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    return web.json_response({"status": "ok"})

async def delete_sub(request):
    sub_id = int(request.match_info.get("id"))
    user_id = int(request.query.get("user_id", 0))
    saved_add = float(request.query.get("saved", 0))

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM subscriptions WHERE id = ?", (sub_id,))
        if user_id and saved_add > 0:
            await db.execute(
                "INSERT INTO savings (user_id, saved_month) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET saved_month = saved_month + ?",
                (user_id, saved_add, saved_add)
            )
        await db.commit()
    return web.json_response({"status": "ok"})

async def keep_alive():
    last_notified_date = None
    while True:
        await asyncio.sleep(60)
        if WEBAPP_URL.startswith("https://"):
            try:
                async with ClientSession() as session:
                    await session.get(WEBAPP_URL)
            except Exception:
                pass

        msk_now = datetime.now(timezone(timedelta(hours=3)))
        today_str = msk_now.strftime("%Y-%m-%d")
        if msk_now.hour == 10 and last_notified_date != today_str:
            last_notified_date = today_str
            tomorrow_day = (msk_now + timedelta(days=1)).day
                        async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row
                cursor = await db.execute("SELECT * FROM subscriptions WHERE billing_day = ?", (tomorrow_day,))
                rows = await cursor.fetchall()
                for row in rows:
                    prefix = "⚠️ ЗАВТРА ЗАКАНЧИВАЕТСЯ ПРОБНЫЙ ПЕРИОД!" if row["is_trial"] else "🔔 Напоминание о списании"
                    try:
                        await bot.send_message(
                            row["user_id"],
                            f"{prefix}\n\nЗавтра ({tomorrow_day}-го числа) спишется {row['price']} ₽ за **{row['name']}**.",
                            parse_mode="Markdown"
                        )
                    except Exception:
                        pass

async def main():
    global BOT_USERNAME_CACHE
    await init_db()
    me = await bot.get_me()
    if me and me.username:
        BOT_USERNAME_CACHE = me.username
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/subs", get_subs)
    app.router.add_post("/api/subs", add_sub)
    app.router.add_delete("/api/subs/{id}", delete_sub)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    asyncio.create_task(keep_alive())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
