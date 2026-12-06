import asyncio
import os
import re
import secrets
from datetime import datetime, timezone, timedelta
import asyncpg
from aiohttp import web, ClientSession
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("RENDER_EXTERNAL_URL", "https://example.com")
PORT = int(os.getenv("PORT", 8080))
DATABASE_URL = os.getenv("DATABASE_URL", "")
BOT_USERNAME_CACHE = "antisub_app_bot"
ADMIN_ID = 7212266417

def _pg_sql(sql: str) -> str:
    sql = sql.replace("user_id INTEGER", "user_id BIGINT").replace("referrer_id INTEGER", "referrer_id BIGINT")
    sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    idx = 0
    while "?" in sql:
        idx += 1
        sql = sql.replace("?", f"${idx}", 1)
    return sql

class PgCursor:
    def __init__(self, rows, as_dict: bool):
        self._rows = rows or []
        self._as_dict = as_dict
    async def fetchone(self):
        if not self._rows:
            return None
        return dict(self._rows[0]) if self._as_dict else tuple(self._rows[0].values())
    async def fetchall(self):
        if self._as_dict:
            return [dict(r) for r in self._rows]
        return [tuple(r.values()) for r in self._rows]
        
_POOL = None

class PgConn:
    def __init__(self):
        self.row_factory = None
        self._conn = None
    async def __aenter__(self):
        global _POOL
        if _POOL is None:
            _POOL = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5, statement_cache_size=0)
        self._conn = await _POOL.acquire()
        return self
    async def __aexit__(self, *args):
        if self._conn and _POOL:
            await _POOL.release(self._conn)
    async def execute(self, sql, params=()):
        q = _pg_sql(sql)
        if q.lstrip().upper().startswith("SELECT"):
            rows = await self._conn.fetch(q, *params)
            return PgCursor(rows, bool(self.row_factory))
        await self._conn.execute(q, *params)
        return PgCursor([], False)
    async def commit(self):
        pass

class aiosqlite:
    Row = True
    @staticmethod
    def connect(_):
        return PgConn()

DB_PATH = "supabase"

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
        body.gold-theme {
            --bg: #0f172a; --secondary-bg: #1e293b; --text: #f8fafc; --hint: #94a3b8; --btn: #f59e0b; --btn-text: #000000;
        }
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
        body { background: var(--bg); color: var(--text); margin: 0; padding: 14px 14px 74px; }
        .top-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
        .rank-badge { background: var(--secondary-bg); padding: 5px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
        .pro-pill { background: linear-gradient(135deg, #f59e0b, #d97706); color: #fff; padding: 5px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
        .card-summary {
            background: linear-gradient(135deg, var(--btn), #4f46e5);
            color: #fff; padding: 18px; border-radius: 16px; margin-bottom: 10px;
        }
        .card-summary h2 { margin: 0; font-size: 30px; }
        .card-summary p { margin: 4px 0 0; opacity: 0.9; font-size: 13px; }
                .forecast-row { display: flex; gap: 8px; margin-top: 12px; }
        .forecast-box { flex: 1; background: rgba(0,0,0,0.2); padding: 8px 10px; border-radius: 10px; font-size: 12px; }
        .forecast-box b { display: block; font-size: 14px; margin-top: 2px; }
        .share-btn {
            margin-top: 12px; width: 100%; background: rgba(255,255,255,0.2);
            color: #fff; border: 1px solid rgba(255,255,255,0.35);
            padding: 9px; border-radius: 10px; font-size: 13px; font-weight: 600; cursor: pointer;
        }
        .saved-card {
            background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.3);
            color: #059669; padding: 10px 14px; border-radius: 12px; margin-bottom: 12px;
            display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 700;
        }
        .quick-scroll { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 6px; margin-bottom: 10px; }
        .quick-scroll::-webkit-scrollbar { display: none; }
        .chip {
            background: var(--secondary-bg); color: var(--text); border: 1px solid rgba(128,128,128,0.2);
            padding: 6px 11px; border-radius: 20px; font-size: 12px; white-space: nowrap; cursor: pointer;
        }
        .form-box, .box {
            background: var(--secondary-bg); padding: 14px; border-radius: 14px;
            margin-bottom: 14px; display: flex; flex-direction: column; gap: 10px;
        }
        input, textarea {
            width: 100%; padding: 11px; border-radius: 10px;
            border: 1px solid rgba(128,128,128,0.2); background: var(--bg);
            color: var(--text); font-size: 14px;
        }
        .row { display: flex; gap: 8px; }
        .checkbox-row { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--hint); }
        .checkbox-row input { width: auto; }
        button.primary {
            background: var(--btn); color: var(--btn-text); border: none;
            padding: 12px; border-radius: 10px; font-size: 14px; font-weight: 600; cursor: pointer;
        }
        button.secondary {
            background: rgba(37, 99, 235, 0.12); color: var(--btn); border: none;
            padding: 10px; border-radius: 10px; font-size: 13px; font-weight: 600; cursor: pointer;
        }
        .sub-list { display: flex; flex-direction: column; gap: 10px; }
        .sub-item { background: var(--secondary-bg); padding: 12px; border-radius: 12px; display: flex; flex-direction: column; gap: 8px; }
        .sub-info h4 { margin: 0 0 3px; font-size: 15px; display: flex; align-items: center; gap: 6px; }
        .sub-info span { font-size: 12px; color: var(--hint); }
        .badge-trial { background: #ef4444; color: #fff; font-size: 10px; padding: 2px 6px; border-radius: 6px; font-weight: bold; }
        .price { font-weight: 700; font-size: 15px; }
        .del-btn { background: rgba(239, 68, 68, 0.15); color: #ef4444; border: none; width: 28px; height: 28px; border-radius: 8px; cursor: pointer; font-weight: bold; }
        .tab-bar {
            position: fixed; bottom: 0; left: 0; right: 0; background: var(--secondary-bg);
            display: flex; border-top: 1px solid rgba(128,128,128,0.15); padding: 6px 0; z-index: 100;
        }
        .tab-btn { flex: 1; background: none; border: none; color: var(--hint); font-size: 11px; font-weight: 600; padding: 6px 0; cursor: pointer; }
        .tab-btn.active { color: var(--btn); }
        .screen { display: none; }
        .screen.active { display: block; }
        .lock-overlay { background: var(--secondary-bg); padding: 20px; border-radius: 14px; text-align: center; }
        .hack-item { border-bottom: 1px solid rgba(128,128,128,0.15); padding-bottom: 10px; margin-bottom: 10px; }
        .hack-item:last-child { border: none; margin: 0; padding: 0; }
    </style>
</head>
<body>
    <div class="top-header">
        <span id="userRank" class="rank-badge">🌱 Новичок</span>
        <div style="display: flex; gap: 6px; align-items: center;">
            <button id="themeToggleBtn" onclick="toggleTheme()" style="display: none; background: var(--secondary-bg); color: var(--text); border: 1px solid rgba(128,128,128,0.2); padding: 4px 9px; border-radius: 20px; font-size: 12px; font-weight: 600; cursor: pointer;">🎨 Тема</button>
            <span id="proStatus" class="rank-badge">Загрузка...</span>
        </div>
    </div>

    <div id="screen-subs" class="screen active">
        <div class="card-summary">
            <p>Расходы на подписки в месяц</p>
            <h2 id="totalMonth">0 ₽</h2>
            <p id="totalYear">В год: 0 ₽</p>
            <div class="forecast-row">
                <div class="forecast-box">Ближайшее списание<b id="nextBillText">Нет данных</b></div>
                <div class="forecast-box">Остаток до конца мес.<b id="restMonthText">0 ₽</b></div>
            </div>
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
                    <div style="font-size: 11px; color: var(--hint); margin-top: 3px; padding-left: 4px;">число месяца (1–31)</div>
                </div>
            </div>
            <label class="checkbox-row">
                <input type="checkbox" id="isTrial">
                Это пробный период (напомнить жестче!)
            </label>
            <button class="primary" onclick="addSubscription()">+ Добавить подписку</button>
            <button class="secondary" onclick="toggleSmsBox()">📋 Вставить из SMS / выписки банка</button>
            <div id="smsBox" style="display: none; flex-direction: column; gap: 8px; margin-top: 6px;">
                <textarea id="smsText" rows="4" placeholder="Вставьте текст SMS или выписки (например: Списание 399р Яндекс Плюс 15.11)..."></textarea>
                <button class="primary" onclick="parseSms()">Найти и добавить подписки</button>
            </div>
        </div>

        <h3 style="margin: 0 0 10px; font-size: 16px;">Мои активные подписки</h3>
        <div class="sub-list" id="subList"></div>
    </div>
        <div id="screen-hacks" class="screen">
        <div id="hacksLocked" class="lock-overlay">
            <h3>🔒 Раздел закрыт</h3>
            <p style="font-size: 13px; color: var(--hint);">Пригласите всего <b>1 друга</b> по своей ссылке (или активируйте PRO), чтобы открыть умный анализ трат и секреты экономии до 50% на подписках.</p>
            <button class="primary" onclick="switchTab('ref')">Пригласить 1 друга</button>
        </div>
        <div id="hacksContent" style="display: none;">
            <div class="box">
                <h3 style="margin: 0; font-size: 16px;">📊 Умный анализ твоих трат</h3>
                <p id="workHoursText" style="margin: 0; font-size: 13px; color: var(--hint);"></p>
            </div>
            <div class="box">
                <h3 style="margin: 0 0 6px; font-size: 16px;">💡 Как платить за подписки в 2 раза меньше</h3>
                <div class="hack-item"><b>1. Семейные тарифы на 4-х</b><br><span style="font-size: 13px; color: var(--hint);">Яндекс Плюс, СберПрайм и Spotify позволяют добавить до 3–5 аккаунтов. Скидывайтесь с друзьями и платите 80 ₽ вместо 399 ₽.</span></div>
                <div class="hack-item"><b>2. Оплата бонусами и кешбэком</b><br><span style="font-size: 13px; color: var(--hint);">В Т-Банке, Сбере и Альфе раз в месяц выпадает категория повышенного кешбэка на онлайн-сервисы и маркетплейсы (до 100% на первый месяц).</span></div>
                <div class="hack-item"><b>3. Кнопка «Хочу отменить»</b><br><span style="font-size: 13px; color: var(--hint);">При попытке отменить Иви, Okko или Яндекс Плюс в личном кабинете сервис часто предлагает скидку 50% на следующие 3 месяца, чтобы удержать вас.</span></div>
            </div>
        </div>
    </div>

    <div id="screen-family" class="screen">
        <div id="familyLocked" class="lock-overlay">
            <h3>👨‍👩‍👧 Семейный бюджет закрыт</h3>
            <p style="font-size: 13px; color: var(--hint);">Пригласите <b>3 друзей</b> (или получите PRO), чтобы объединить список подписок с партнером и получать общие пуши.</p>
            <button class="primary" onclick="switchTab('ref')">Перейти к приглашениям</button>
        </div>
        <div id="familyContent" style="display: none;">
            <div class="box">
                <h3 style="margin: 0; font-size: 16px;">👨‍👩‍👧 Общий список подписок</h3>
                <p style="margin: 0; font-size: 13px; color: var(--hint);">Отправьте этот код партнеру, чтобы вести общие траты вместе:</p>
                <div id="familyCodeDisplay" style="font-size: 20px; font-weight: 800; text-align: center; padding: 10px; background: var(--bg); border-radius: 10px;">—</div>
                <div class="row">
                    <input type="text" id="joinCodeInput" placeholder="Введите код партнера">
                    <button class="primary" onclick="joinFamily()" style="white-space: nowrap;">Войти</button>
                </div>
            </div>
        </div>
    </div>

    <div id="screen-ref" class="screen">
        <div class="box">
            <h3 style="margin: 0; font-size: 16px;">🎁 Приглашай друзей — забирай бонусы</h3>
            <p style="margin: 0; font-size: 13px; color: var(--hint);">Приглашено друзей: <b id="refCountText" style="color: var(--text);">0</b></p>
            <div style="font-size: 12px; line-height: 1.6;">
                • <b>1 друг:</b> Умный анализ + Лайфхаки экономии 50%<br>
                • <b>3 друга:</b> Семейный доступ + Темная тема<br>
                • <b>Каждые 5 друзей (5, 10, 15...):</b> +5 дней статуса <b>PRO</b>!
            </div>
            <button class="primary" onclick="inviteFriend()">📩 Отправить приглашение другу</button>
        </div>
        <div class="box">
            <h3 style="margin: 0 0 6px; font-size: 16px;">🏆 Топ-10 экономных участников</h3>
            <div id="leaderboardList" style="font-size: 13px; display: flex; flex-direction: column; gap: 6px;"></div>
        </div>
    </div>

    <div class="tab-bar">
        <button class="tab-btn active" id="tab-subs" onclick="switchTab('subs')">💳 Подписки</button>
        <button class="tab-btn" id="tab-hacks" onclick="switchTab('hacks')">💡 Анализ</button>
        <button class="tab-btn" id="tab-family" onclick="switchTab('family')">👨‍👩‍👧 Семья</button>
        <button class="tab-btn" id="tab-ref" onclick="switchTab('ref')">🎁 Друзья</button>
    </div>
    <script>
        var botUsername = "__BOT_USERNAME__";
        var userId = 123456789;
        var userName = "Пользователь";
        var currentYearSum = 0;

        try {
            if (window.Telegram && window.Telegram.WebApp) {
                window.Telegram.WebApp.expand();
                if (window.Telegram.WebApp.initDataUnsafe && window.Telegram.WebApp.initDataUnsafe.user) {
                    userId = window.Telegram.WebApp.initDataUnsafe.user.id;
                    userName = window.Telegram.WebApp.initDataUnsafe.user.first_name || "Пользователь";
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

        function switchTab(tab) {
            var screens = document.querySelectorAll('.screen');
            var btns = document.querySelectorAll('.tab-btn');
            for (var i = 0; i < screens.length; i++) screens[i].classList.remove('active');
            for (var j = 0; j < btns.length; j++) btns[j].classList.remove('active');
            document.getElementById('screen-' + tab).classList.add('active');
            document.getElementById('tab-' + tab).classList.add('active');
        }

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

        function toggleSmsBox() {
            var box = document.getElementById('smsBox');
            box.style.display = (box.style.display === 'none') ? 'flex' : 'none';
        }

        async function parseSms() {
            var txt = document.getElementById('smsText').value.trim();
            if (!txt) return;
            var res = await fetch('/api/parse_sms', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, text: txt })
            });
            var data = await res.json();
            alert('Найдено и добавлено подписок: ' + (data.added || 0));
            document.getElementById('smsText').value = '';
            document.getElementById('smsBox').style.display = 'none';
            loadSubscriptions();
        }
                function getManageUrl(name) {
            var n = name.toLowerCase();
            if (n.indexOf('яндекс') !== -1 || n.indexOf('yandex') !== -1 || n.indexOf('плюс') !== -1) return 'https://' + 'plus.yandex.ru' + '/my';
            if (n.indexOf('кинопоиск') !== -1) return 'https://' + 'www.kinopoisk.ru' + '/myplus/';
            if (n.indexOf('телеграм') !== -1 || n.indexOf('telegram') !== -1) return 'https://' + 't.me' + '/PremiumBot';
            if (n.indexOf('вк') !== -1 || n.indexOf('vk') !== -1) return 'https://' + 'vk.com' + '/settings?act=payments';
            if (n.indexOf('сбер') !== -1 || n.indexOf('прайм') !== -1) return 'https://' + 'https://sberbank.com' + '/sberprime';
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
            if (n.indexOf('spotify') !== -1 || n.indexOf('спотифай') !== -1) return 'https://' + 'https://spotify.com' + '/account/overview/';
            if (n.indexOf('apple') !== -1 || n.indexOf('эпл') !== -1 || n.indexOf('icloud') !== -1) return 'https://' + 'https://apple.com' + '/account/subscriptions';
            if (n.indexOf('google') !== -1 || n.indexOf('гугл') !== -1 || n.indexOf('youtube') !== -1 || n.indexOf('ютуб') !== -1) return 'https://' + 'https://google.com' + '/store/account/subscriptions';
            return 'https://' + 'ya.ru' + '/search/?text=' + encodeURIComponent('как отключить подписку ' + name);
        }

        function manageSubscription(btn) {
            var name = btn.getAttribute('data-name') || '';
            var url = getManageUrl(name);
            if (window.Telegram && window.Telegram.WebApp) {
                if (url.indexOf('https://' + 't.me') === 0) window.Telegram.WebApp.openTelegramLink(url);
                else window.Telegram.WebApp.openLink(url);
            } else {
                window.open(url, '_blank');
            }
        }

        function shareStats() {
            var shareText = 'Оказывается, я трачу на подписки ' + currentYearSum.toLocaleString('ru-RU') + ' ₽ в год 😱 А сколько сливаешь ты? Посчитай за 30 секунд:';
            var botLink = 'https://' + 't.me' + '/' + botUsername + '?start=ref_' + userId;
            var shareUrl = 'https://' + 't.me' + '/share/url?url=' + encodeURIComponent(botLink) + '&text=' + encodeURIComponent(shareText);
            if (window.Telegram && window.Telegram.WebApp) window.Telegram.WebApp.openTelegramLink(shareUrl);
            else window.open(shareUrl, '_blank');
        }

        function inviteFriend() {
            var shareText = 'Держи крутой трекер подписок в Telegram — напоминает отключить пробный период до списания и помогает экономить деньги:';
            var botLink = 'https://' + 't.me' + '/' + botUsername + '?start=ref_' + userId;
            var shareUrl = 'https://' + 't.me' + '/share/url?url=' + encodeURIComponent(botLink) + '&text=' + encodeURIComponent(shareText);
            if (window.Telegram && window.Telegram.WebApp) window.Telegram.WebApp.openTelegramLink(shareUrl);
            else window.open(shareUrl, '_blank');
        }

        function toggleTheme() {
            if (document.body.classList.contains('gold-theme')) {
                document.body.classList.remove('gold-theme');
                localStorage.setItem('antisub_theme', 'light');
            } else {
                document.body.classList.add('gold-theme');
                localStorage.setItem('antisub_theme', 'gold');
            }
        }

        async function joinFamily() {
            var code = document.getElementById('joinCodeInput').value.trim().toUpperCase();
            if (!code) return;
            var res = await fetch('/api/join_family', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, code: code })
            });
            var data = await res.json();
            if (data.status === 'ok') {
                alert('Вы успешно подключились к семейному списку!');
                loadSubscriptions();
            } else {
                alert('Код не найден. Проверьте правильность ввода.');
            }
        }
                async function loadSubscriptions() {
            try {
                var res = await fetch('/api/subs?user_id=' + userId + '&name=' + encodeURIComponent(userName));
                var data = await res.json();
                var list = document.getElementById('subList');
                list.innerHTML = '';
                var monthSum = 0;
                var restMonth = 0;
                var today = new Date().getDate();
                var nearestSub = null;
                var minDiff = 99;

                if (!data.subscriptions || data.subscriptions.length === 0) {
                    list.innerHTML = '<p style="color: var(--hint); text-align: center;">Пока нет добавленных подписок</p>';
                } else {
                    for (var i = 0; i < data.subscriptions.length; i++) {
                        var sub = data.subscriptions[i];
                        monthSum += sub.price;
                        if (sub.billing_day >= today) restMonth += sub.price;
                        var diff = (sub.billing_day >= today) ? (sub.billing_day - today) : (30 - today + sub.billing_day);
                        if (diff < minDiff) { minDiff = diff; nearestSub = sub; }

                        var badge = sub.is_trial ? '<span class="badge-trial">ПРОБНЫЙ</span>' : '';
                        var cleanName = sub.name.replace(/"/g, '');
                        list.innerHTML += '<div class="sub-item"><div style="display: flex; justify-content: space-between; align-items: center;"><div class="sub-info"><h4>' + sub.name + ' ' + badge + '</h4><span>Списание ' + sub.billing_day + '-го числа</span></div><span class="price">' + sub.price + ' ₽</span></div><div style="display: flex; justify-content: flex-end; align-items: center; gap: 8px; border-top: 1px solid rgba(128,128,128,0.12); padding-top: 8px;"><button data-name="' + cleanName + '" onclick="manageSubscription(this)" style="background: rgba(37, 99, 235, 0.12); color: var(--btn); border: none; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;">Управлять ↗</button><button class="del-btn" onclick="deleteSubscription(' + sub.id + ', ' + sub.price + ', this)"
                    }
                }

                currentYearSum = monthSum * 12;
                document.getElementById('totalMonth').innerText = monthSum.toLocaleString('ru-RU') + ' ₽';
                document.getElementById('totalYear').innerText = 'В год уходит: ' + currentYearSum.toLocaleString('ru-RU') + ' ₽';
                document.getElementById('savedTotal').innerText = (data.saved_year || 0).toLocaleString('ru-RU') + ' ₽';
                document.getElementById('restMonthText').innerText = restMonth.toLocaleString('ru-RU') + ' ₽';
                if (nearestSub) {
                    var when = (minDiff === 0) ? 'Сегодня' : ('Через ' + minDiff + ' дн.');
                    document.getElementById('nextBillText').innerText = when + ' · ' + nearestSub.name;
                } else {
                    document.getElementById('nextBillText').innerText = 'Нет данных';
                }

                var refs = data.referrals || 0;
                var isPro = data.is_pro || false;
                document.getElementById('refCountText').innerText = refs;
                document.getElementById('familyCodeDisplay').innerText = data.family_code || '—';

                if (isPro) {
                    document.getElementById('proStatus').className = 'pro-pill';
                    var daysText = (data.pro_days_left === -1) ? 'НАВСЕГДА' : ('ост. ' + data.pro_days_left + ' дн.');
                    document.getElementById('proStatus').innerText = '👑 PRO (' + daysText + ')';
                } else {
                    document.getElementById('proStatus').className = 'rank-badge';
                    document.getElementById('proStatus').innerText = 'Тариф FREE';
                }

                if (refs >= 5 || isPro) document.getElementById('userRank').innerText = '🥷 Финансовый ниндзя';
                else if (refs >= 1) document.getElementById('userRank').innerText = '🛡 Спасатель бюджета';
                else document.getElementById('userRank').innerText = '🌱 Новичок';

                if (refs >= 3 || isPro) {
                    document.getElementById('themeToggleBtn').style.display = 'inline-block';
                    var savedTheme = localStorage.getItem('antisub_theme');
                    if (savedTheme !== 'light') document.body.classList.add('gold-theme');
                }
                if (refs >= 1 || isPro) {
                    document.getElementById('hacksLocked').style.display = 'none';
                    document.getElementById('hacksContent').style.display = 'block';
                    var hours = Math.round(currentYearSum / 500);
                    document.getElementById('workHoursText').innerText = 'Твои подписки стоят ' + currentYearSum.toLocaleString('ru-RU') + ' ₽ в год — это примерно ' + hours + ' часов (или ' + Math.ceil(hours / 8) + ' рабочих дней) твоей жизни.';
                }
                if (refs >= 3 || isPro) {
                    document.getElementById('familyLocked').style.display = 'none';
                    document.getElementById('familyContent').style.display = 'block';
                }

                var lbHtml = '';
                var leaders = data.leaders || [];
                for (var k = 0; k < leaders.length; k++) {
                    lbHtml += '<div style="display: flex; justify-content: space-between;"><span>' + (k + 1) + '. ' + leaders[k].name + '</span><b>' + leaders[k].saved.toLocaleString('ru-RU') + ' ₽</b></div>';
                }
                document.getElementById('leaderboardList').innerHTML = lbHtml || '<span style="color: var(--hint);">Пока пусто — стань первым!</span>';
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

            document.getElementById('name').value = '';
            document.getElementById('price').value = '';
            document.getElementById('day').value = '';
            document.getElementById('isTrial').checked = false;

            var list = document.getElementById('subList');
            if (list.innerText.indexOf('Пока нет') !== -1) list.innerHTML = '';
            var badge = is_trial ? '<span class="badge-trial">ПРОБНЫЙ</span>' : '';
            var cleanName = name.replace(/"/g, '');
            list.insertAdjacentHTML('afterbegin', '<div class="sub-item" style="opacity:0.75;"><div style="display: flex; justify-content: space-between; align-items: center;"><div class="sub-info"><h4>' + name + ' ' + badge + '</h4><span>Списание ' + billing_day + '-го числа · сохраняется...</span></div><span class="price">' + price + ' ₽</span></div></div>');

            try {
                var res = await fetch('/api/subs', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: userId, name: name, price: price, billing_day: billing_day, is_trial: is_trial })
                });
                if (!res.ok) {
                    alert('Сервер вернул ошибку: ' + res.status);
                }
                loadSubscriptions();
            } catch (err) {
                alert('Ошибка при сохранении: ' + err.message);
            }
        }

        async function deleteSubscription(id, price, btn) {
            var countAsSaved = confirm('Вы отключили эту подписку? Добавить ' + (price * 12) + ' ₽/год в копилку экономии?');
            if (btn) {
                var card = btn.closest('.sub-item');
                if (card) card.remove();
            }
            await fetch('/api/subs/' + id + '?user_id=' + userId + '&saved=' + (countAsSaved ? price : 0), { method: 'DELETE' });
            loadSubscriptions();
        }

    </script>
</body>
</html>"""

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("CREATE TABLE IF NOT EXISTS subscriptions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, price REAL NOT NULL, billing_day INTEGER NOT NULL, is_trial INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT, referrer_id INTEGER, ref_count INTEGER DEFAULT 0, pro_until TEXT, family_code TEXT, family_group TEXT, saved_month REAL DEFAULT 0)")
        await db.commit()

async def ensure_user(db, user_id: int, first_name: str = "Пользователь"):
    cursor = await db.execute("SELECT user_id, family_code, family_group FROM users WHERE user_id = ?", (user_id,))
    row = await cursor.fetchone()
    if not row:
        code = secrets.token_hex(3).upper()
        await db.execute("INSERT INTO users (user_id, first_name, ref_count, family_code, family_group, saved_month) VALUES (?, ?, 0, ?, ?, 0)", (user_id, first_name, code, code))
        await db.commit()
    elif first_name and first_name != "Пользователь":
        await db.execute("UPDATE users SET first_name = ? WHERE user_id = ?", (first_name, user_id))
        await db.commit()

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    first_name = message.from_user.first_name or "Пользователь"
    args = message.text.split()
    ref_id = None
    if len(args) > 1 and args[1].startswith("ref_"):
        try:
            candidate = int(args[1].replace("ref_", ""))
            if candidate != user_id:
                ref_id = candidate
        except ValueError:
            pass

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        exists = await cursor.fetchone()
        await ensure_user(db, user_id, first_name)
        if not exists and ref_id:
            await db.execute("UPDATE users SET referrer_id = ? WHERE user_id = ?", (ref_id, user_id))
            await db.execute("UPDATE users SET ref_count = ref_count + 1 WHERE user_id = ?", (ref_id,))
            r_cur = await db.execute("SELECT ref_count, pro_until FROM users WHERE user_id = ?", (ref_id,))
            r_row = await r_cur.fetchone()
            if r_row:
                new_count = r_row[0]
                bonus_msg = ""
                if new_count % 5 == 0:
                    base_dt = datetime.fromisoformat(r_row[1]) if (r_row[1] and datetime.fromisoformat(r_row[1]) > datetime.now()) else datetime.now()
                    new_pro = (base_dt + timedelta(days=5)).isoformat()
                    await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_pro, ref_id))
                    bonus_msg = "\n👑 Начислен бонус: **+5 дней статуса PRO**!"
                try:
                    await bot.send_message(ref_id, f"🎉 По твоей ссылке присоединился друг! Всего приглашено: **{new_count}**.{bonus_msg}", parse_mode="Markdown")
                except Exception:
                    pass
        await db.commit()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Мои подписки", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    await message.answer(
        f"Привет, {first_name}! 👋\n\n"
        "Знаешь, сколько денег тихо утекает с карты на забытые подписки и пробные периоды за год? Обычно от 15 000 до 40 000 ₽ 💸\n\n"
        "Я помогу взять все автосписания под жесткий контроль:\n"
        "• покажу реальную сумму трат в месяц и год\n"
        "• напомню отключить пробный период до списания\n"
        "• помогу навести порядок в регулярных платежах\n\n"
        "Жми кнопку ниже и проверь свои подписки за 30 секунд 👇",
        reply_markup=kb
)
@dp.message(lambda m: m.text == "/admin" and m.from_user.id == ADMIN_ID)
async def admin_panel(message: types.Message):
    async with aiosqlite.connect(DB_PATH) as db:
        u_cur = await db.execute("SELECT COUNT(*), SUM(ref_count), SUM(saved_month) FROM users")
        u_row = await u_cur.fetchone()
        s_cur = await db.execute("SELECT COUNT(*), SUM(price) FROM subscriptions")
        s_row = await s_cur.fetchone()
        p_cur = await db.execute("SELECT COUNT(*) FROM users WHERE pro_until > ?", (datetime.now().isoformat(),))
        pro_users = (await p_cur.fetchone())[0] or 0

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Обновить статистику", callback_data="admin_refresh")],
        [InlineKeyboardButton(text="🗑 Сбросить базу данных", callback_data="admin_reset_ask")]
    ])
    await message.answer(
        "👑 **Админ-панель AntiSub**\n\n"
        f"👥 Всего пользователей: **{u_row[0] or 0}**\n"
        f"🤝 Пришли по рефералке: **{u_row[1] or 0}**\n"
        f"👑 Активных PRO: **{pro_users}**\n"
        f"💳 Добавлено подписок: **{s_row[0] or 0}** (на {(s_row[1] or 0) * 12:,.0f} ₽/год)\n"
        f"💰 Сэкономлено людьми: **{(u_row[2] or 0) * 12:,.0f} ₽/год**\n\n"
        "**Команды управления:**\n"
        "• `/send Текст` — рассылка всем\n"
        "• `/givepro ID дни` — выдать PRO (напр. `/givepro 123456 30`)",
        parse_mode="Markdown",
        reply_markup=kb
    )

@dp.callback_query(lambda c: c.data in ["admin_refresh", "admin_reset_ask", "admin_reset_confirm"] and c.from_user.id == ADMIN_ID)
async def admin_callbacks(call: types.CallbackQuery):
    if call.data == "admin_reset_ask":
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚠️ ДА, УДАЛИТЬ ВСЮ БАЗУ", callback_data="admin_reset_confirm")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_refresh")]
        ])
        await call.message.edit_text("🚨 **Вы уверены?** Это безвозвратно удалит всех пользователей, подписки, рефералов и PRO-статусы!", parse_mode="Markdown", reply_markup=kb)
        await call.answer()
        return

    if call.data == "admin_reset_confirm":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM subscriptions")
            await db.execute("DELETE FROM users")
            await db.commit()
        await call.answer("База данных полностью очищена!", show_alert=True)

    async with aiosqlite.connect(DB_PATH) as db:
        u_cur = await db.execute("SELECT COUNT(*), SUM(ref_count), SUM(saved_month) FROM users")
        u_row = await u_cur.fetchone()
        s_cur = await db.execute("SELECT COUNT(*), SUM(price) FROM subscriptions")
        s_row = await s_cur.fetchone()
        p_cur = await db.execute("SELECT COUNT(*) FROM users WHERE pro_until > ?", (datetime.now().isoformat(),))
        pro_users = (await p_cur.fetchone())[0] or 0

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Обновить статистику", callback_data="admin_refresh")],
        [InlineKeyboardButton(text="🗑 Сбросить базу данных", callback_data="admin_reset_ask")]
    ])
    await call.message.edit_text(
        "👑 **Админ-панель AntiSub**\n\n"
        f"👥 Всего пользователей: **{u_row[0] or 0}**\n"
        f"🤝 Пришли по рефералке: **{u_row[1] or 0}**\n"
        f"👑 Активных PRO: **{pro_users}**\n"
        f"💳 Добавлено подписок: **{s_row[0] or 0}** (на {(s_row[1] or 0) * 12:,.0f} ₽/год)\n"
        f"💰 Сэкономлено людьми: **{(u_row[2] or 0) * 12:,.0f} ₽/год**\n\n"
        "**Команды управления:**\n"
        "• `/send Текст` — рассылка всем\n"
        "• `/givepro ID дни` — выдать PRO (напр. `/givepro 123456 30`)",
        parse_mode="Markdown",
        reply_markup=kb
    )
    await call.answer("Обновлено")

@dp.message(lambda m: m.text and m.text.startswith("/givepro ") and m.from_user.id == ADMIN_ID)
async def admin_give_pro(message: types.Message):
    parts = message.text.split()
    if len(parts) != 3:
        await message.answer("Формат: `/givepro ID_пользователя дни`", parse_mode="Markdown")
        return
    try:
        target_id = int(parts[1])
        days = int(parts[2])
        new_until = (datetime.now() + timedelta(days=days)).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await ensure_user(db, target_id)
            await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_until, target_id))
            await db.commit()
        await message.answer(f"✅ Пользователю `{target_id}` выдан статус **PRO на {days} дн.**", parse_mode="Markdown")
        try:
            await bot.send_message(target_id, f"👑 Вам активирован статус **PRO на {days} дн.**! Обновите приложение, чтобы открыть все функции.", parse_mode="Markdown")
        except Exception:
            pass
    except Exception as e:
        await message.answer(f"Ошибка: {e}")

@dp.message(lambda m: m.text and m.text.startswith("/send ") and m.from_user.id == ADMIN_ID)
async def admin_broadcast(message: types.Message):
    text = message.text[6:].strip()
    if not text:
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Открыть мои подписки", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users")
        users = await cur.fetchall()
    sent, failed = 0, 0
    for (uid,) in users:
        try:
            await bot.send_message(uid, text, reply_markup=kb)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            failed += 1
    await message.answer(f"📢 **Рассылка завершена**\n✅ Доставлено: {sent}\n❌ Не доставлено: {failed}", parse_mode="Markdown")
async def index_handler(request):
    page = HTML_PAGE.replace("__BOT_USERNAME__", BOT_USERNAME_CACHE)
    return web.Response(text=page, content_type="text/html")

async def get_subs(request):
    try:
        user_id = int(request.query.get("user_id", 0))
        first_name = request.query.get("name", "Пользователь")
        if not user_id:
            return web.json_response({"error": "No user_id"}, status=400)
        async with aiosqlite.connect(DB_PATH) as db:
            await ensure_user(db, user_id, first_name)
            db.row_factory = aiosqlite.Row
            u_cur = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            u_row = await u_cur.fetchone()
            group = u_row["family_group"]

            cursor = await db.execute(
                "SELECT s.* FROM subscriptions s JOIN users u ON s.user_id = u.user_id WHERE u.family_group = ? ORDER BY s.billing_day ASC",
                (group,)
            )
            subs = [dict(row) for row in await cursor.fetchall()]

            l_cur = await db.execute("SELECT first_name, saved_month FROM users WHERE saved_month > 0 ORDER BY saved_month DESC LIMIT 10")
            leaders = [{"name": r["first_name"] or "Аноним", "saved": r["saved_month"] * 12} for r in await l_cur.fetchall()]

            now_dt = datetime.now()
            pro_days_left = 0
            is_pro = False
            if user_id == ADMIN_ID:
                is_pro = True
                pro_days_left = -1
            elif u_row["pro_until"]:
                until_dt = datetime.fromisoformat(u_row["pro_until"])
                if until_dt > now_dt:
                    is_pro = True
                    pro_days_left = max(1, (until_dt - now_dt).days + 1)

            return web.json_response({
                "subscriptions": subs,
                "saved_year": (u_row["saved_month"] or 0) * 12,
                "referrals": u_row["ref_count"] or 0,
                "is_pro": is_pro,
                "pro_days_left": pro_days_left,
                "family_code": u_row["family_code"],
                "leaders": leaders
            })
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def add_sub(request):
    data = await request.json()
    user_id = int(data["user_id"])
    name = data["name"]
    price = float(data["price"])
    billing_day = int(data["billing_day"])
    is_trial = int(data.get("is_trial", 0))

    async with aiosqlite.connect(DB_PATH) as db:
        await ensure_user(db, user_id)
        await db.execute("INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) VALUES (?, ?, ?, ?, ?)", (user_id, name, price, billing_day, is_trial))
        await db.commit()

    msk_now = datetime.now(timezone(timedelta(hours=3)))
    tomorrow_day = (msk_now + timedelta(days=1)).day
    if billing_day == tomorrow_day:
        prefix = "⚠️ ЗАВТРА ЗАКАНЧИВАЕТСЯ ПРОБНЫЙ ПЕРИОД!" if is_trial else "🔔 Напоминание о списании"
        try:
            await bot.send_message(user_id, f"{prefix}\n\nЗавтра ({tomorrow_day}-го числа) спишется {price} ₽ за **{name}**.", parse_mode="Markdown")
        except Exception:
            pass
    return web.json_response({"status": "ok"})

async def parse_sms_api(request):
    data = await request.json()
    user_id = int(data["user_id"])
    text = data.get("text", "").lower()
    known = [
        ("яндекс", "Яндекс Плюс", 399), ("кинопоиск", "Кинопоиск", 399),
        ("telegram", "Telegram Premium", 299), ("телеграм", "Telegram Premium", 299),
        ("vk", "VK Музыка", 199), ("вк", "VK Музыка", 199),
        ("сбер", "СберПрайм", 299), ("sber", "СберПрайм", 299),
        ("tinkoff", "Т-Банк Pro", 299), ("т-банк", "Т-Банк Pro", 299),
        ("ozon", "Ozon Premium", 199), ("озон", "Ozon Premium", 199),
        ("ivi", "Иви", 399), ("иви", "Иви", 399), ("okko", "Okko", 399), ("окко", "Okko", 399),
        ("wink", "Wink", 299), ("мтс", "МТС Premium", 249), ("mts", "МТС Premium", 249),
        ("start", "START", 499), ("premier", "PREMIER", 299), ("литрес", "Литрес", 399),
        ("авито", "Авито", 500), ("avito", "Авито", 500), ("spotify", "Spotify", 250),
        ("apple", "iCloud+", 149), ("icloud", "iCloud+", 149), ("youtube", "YouTube Premium", 350)
    ]
    added = 0
    today_day = datetime.now(timezone(timedelta(hours=3))).day
    async with aiosqlite.connect(DB_PATH) as db:
        await ensure_user(db, user_id)
        for key, title, def_price in known:
            if key in text:
                m = re.search(rf"{key}[^\d]{{0,25}}(\d{{2,5}})", text)
                price = float(m.group(1)) if m else float(def_price)
                await db.execute("INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) VALUES (?, ?, ?, ?, 0)", (user_id, title, price, today_day))
                added += 1
        await db.commit()
    return web.json_response({"status": "ok", "added": added})

async def join_family_api(request):
    data = await request.json()
    user_id = int(data["user_id"])
    code = data.get("code", "").strip().upper()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT family_group FROM users WHERE family_code = ?", (code,))
        row = await cur.fetchone()
        if not row:
            return web.json_response({"status": "not_found"}, status=404)
        await db.execute("UPDATE users SET family_group = ? WHERE user_id = ?", (row[0], user_id))
        await db.commit()
    return web.json_response({"status": "ok"})

async def delete_sub(request):
    sub_id = int(request.match_info.get("id"))
    user_id = int(request.query.get("user_id", 0))
    saved_add = float(request.query.get("saved", 0))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM subscriptions WHERE id = ?", (sub_id,))
        if user_id and saved_add > 0:
            await db.execute("UPDATE users SET saved_month = saved_month + ? WHERE user_id = ?", (saved_add, user_id))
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
                cursor = await db.execute("SELECT s.*, u.family_group FROM subscriptions s JOIN users u ON s.user_id = u.user_id WHERE s.billing_day = ?", (tomorrow_day,))
                rows = await cursor.fetchall()
                for row in rows:
                    prefix = "⚠️ ЗАВТРА ЗАКАНЧИВАЕТСЯ ПРОБНЫЙ ПЕРИОД!" if row["is_trial"] else "🔔 Напоминание о списании"
                    f_cur = await db.execute("SELECT user_id FROM users WHERE family_group = ?", (row["family_group"],))
                    for f_user in await f_cur.fetchall():
                        try:
                            await bot.send_message(f_user["user_id"], f"{prefix}\n\nЗавтра ({tomorrow_day}-го числа) спишется {row['price']} ₽ за **{row['name']}**.", parse_mode="Markdown")
                        except Exception:
                            pass

async def main():
    await init_db()
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/subs", get_subs)
    app.router.add_post("/api/subs", add_sub)
    app.router.add_post("/api/parse_sms", parse_sms_api)
    app.router.add_post("/api/join_family", join_family_api)
    app.router.add_delete("/api/subs/{id}", delete_sub)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    asyncio.create_task(keep_alive())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
        
