import asyncio
import os
import re
import secrets
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
import aiosqlite
from aiohttp import web, ClientSession
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import (
    WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton,
    LabeledPrice, PreCheckoutQuery, FSInputFile
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
PAYMENT_TOKEN = os.getenv("PAYMENT_TOKEN", "")
WEBAPP_URL = os.getenv("RENDER_EXTERNAL_URL", "https://example.com")
PORT = int(os.getenv("PORT", 8080))
DB_PATH = "subscriptions.db"
BOT_USERNAME_CACHE = "antisub_app_bot"
ADMIN_ID = 7212266417

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

HTML_PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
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
            --bg: #0f172a; --secondary-bg: #1e293b;
            --text: #f8fafc; --hint: #94a3b8;
            --btn: #f59e0b; --btn-text: #000000;
        }
        * { box-sizing: border-box; font-family: sans-serif; }
        body {
            background: var(--bg); color: var(--text);
            margin: 0; padding: 14px 14px 76px;
        }
        .top-header {
            display: flex; justify-content: space-between;
            align-items: center; margin-bottom: 12px;
        }
        .rank-badge {
            background: var(--secondary-bg); padding: 5px 10px;
            border-radius: 20px; font-size: 12px; font-weight: 700;
        }
        .pro-pill {
            background: linear-gradient(135deg, #f59e0b, #d97706);
            color: #fff; padding: 5px 10px; border-radius: 20px;
            font-size: 12px; font-weight: 700;
        }
        .card-summary {
            background: linear-gradient(135deg, var(--btn), #4f46e5);
            color: #fff; padding: 18px; border-radius: 16px;
            margin-bottom: 10px;
        }
        .card-summary h2 { margin: 0; font-size: 30px; }
        .card-summary p { margin: 4px 0 0; opacity: 0.9; font-size: 13px; }
        .forecast-row { display: flex; gap: 8px; margin-top: 12px; }
        .forecast-box {
            flex: 1; background: rgba(0,0,0,0.2);
            padding: 8px 10px; border-radius: 10px; font-size: 12px;
        }
        .forecast-box b { display: block; font-size: 14px; margin-top: 2px; }
        .share-btn {
            margin-top: 12px; width: 100%; background: rgba(255,255,255,0.2);
            color: #fff; border: 1px solid rgba(255,255,255,0.35);
            padding: 9px; border-radius: 10px; font-size: 13px;
            font-weight: 600; cursor: pointer;
        }
        .saved-card {
            background: rgba(16, 185, 129, 0.12);
            border: 1px solid rgba(16, 185, 129, 0.3); color: #059669;
            padding: 10px 14px; border-radius: 12px; margin-bottom: 12px;
            display: flex; justify-content: space-between;
            align-items: center; font-size: 13px; font-weight: 700;
        }
        .quick-scroll {
            display: flex; gap: 8px; overflow-x: auto;
            padding-bottom: 6px; margin-bottom: 10px;
        }
        .chip {
            background: var(--secondary-bg); color: var(--text);
            border: 1px solid rgba(128,128,128,0.2); padding: 6px 11px;
            border-radius: 20px; font-size: 12px; white-space: nowrap;
        }
        .form-box, .box {
            background: var(--secondary-bg); padding: 14px;
            border-radius: 14px; margin-bottom: 14px;
            display: flex; flex-direction: column; gap: 10px;
        }
        input, textarea {
            width: 100%; padding: 11px; border-radius: 10px;
            border: 1px solid rgba(128,128,128,0.2);
            background: var(--bg); color: var(--text); font-size: 14px;
        }
        .row { display: flex; gap: 8px; }
        .checkbox-row {
            display: flex; align-items: center; gap: 8px;
            font-size: 13px; color: var(--hint);
        }
        .checkbox-row input { width: auto; }
        button.primary {
            background: var(--btn); color: var(--btn-text); border: none;
            padding: 12px; border-radius: 10px; font-size: 14px; font-weight: 600;
        }
        button.secondary {
            background: rgba(37, 99, 235, 0.12); color: var(--btn);
            border: none; padding: 10px; border-radius: 10px;
            font-size: 13px; font-weight: 600;
        }
        .sub-list { display: flex; flex-direction: column; gap: 10px; }
        .sub-item {
            background: var(--secondary-bg); padding: 12px;
            border-radius: 12px; display: flex; flex-direction: column; gap: 8px;
        }
        .sub-info h4 { margin: 0 0 3px; font-size: 15px; }
        .sub-info span { font-size: 12px; color: var(--hint); }
        .badge-trial {
            background: #ef4444; color: #fff; font-size: 10px;
            padding: 2px 6px; border-radius: 6px; font-weight: bold;
        }
        .price { font-weight: 700; font-size: 15px; }
        .del-btn {
            background: rgba(239, 68, 68, 0.15); color: #ef4444;
            border: none; width: 28px; height: 28px; border-radius: 8px;
        }
        .plan-card {
            background: var(--bg); border: 1.5px solid rgba(128,128,128,0.25);
            padding: 14px; border-radius: 12px; display: flex;
            justify-content: space-between; align-items: center;
        }
        .plan-card.best { border-color: #f59e0b; background: rgba(245, 158, 11, 0.08); }
        .plan-badge {
            background: #f59e0b; color: #000; font-size: 10px;
            font-weight: 800; padding: 2px 6px; border-radius: 6px;
        }
        .tab-bar {
            position: fixed; bottom: 0; left: 0; right: 0;
            background: var(--secondary-bg); display: flex;
            border-top: 1px solid rgba(128,128,128,0.15); padding: 6px 0;
        }
        .tab-btn {
            flex: 1; background: none; border: none; color: var(--hint);
            font-size: 10px; font-weight: 600; padding: 6px 0;
        }
        .tab-btn.active { color: var(--btn); }
        .screen { display: none; }
        .screen.active { display: block; }
        .lock-overlay {
            background: var(--secondary-bg); padding: 20px;
            border-radius: 14px; text-align: center;
        }
        .hack-item {
            border-bottom: 1px solid rgba(128,128,128,0.15);
            padding-bottom: 10px; margin-bottom: 10px;
        }
    </style>
</head>
<body>
    <div class="top-header">
        <span id="userRank" class="rank-badge">🌱 Новичок</span>
        <div style="display: flex; gap: 6px; align-items: center;">
            <button id="themeToggleBtn" onclick="toggleTheme()" style="display: none;">🎨 Тема</button>
            <span id="proStatus" class="rank-badge">Тариф FREE</span>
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
            <button class="share-btn" onclick="shareStats()">📤 Поделиться результатом</button>
        </div>

        <div class="saved-card">
            <span>💰 Сэкономлено за год:</span>
            <span id="savedTotal">0 ₽</span>
        </div>

        <div style="font-size: 12px; color: var(--hint); margin-bottom: 6px;">Быстрый выбор:</div>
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
            <button class="secondary" onclick="toggleSmsBox()">📋 Вставить из SMS / выписки</button>
            <div id="smsBox" style="display: none; flex-direction: column; gap: 8px;">
                <textarea id="smsText" rows="3" placeholder="Вставьте текст SMS..."></textarea>
                <button class="primary" onclick="parseSms()">Найти и добавить</button>
            </div>
        </div>

        <h3 style="margin: 0 0 10px; font-size: 16px;">Мои активные подписки</h3>
        <div class="sub-list" id="subList"></div>
    </div>
    <div id="screen-analytics" class="screen">
        <div id="hacksLocked" class="lock-overlay">
            <h3>🔒 Раздел «Анализ» доступен на PRO</h3>
            <p style="font-size: 13px; color: var(--hint);">
                Активируйте PRO, чтобы увидеть цену подписок в рабочих часах и 5 схем экономии.
            </p>
            <button class="primary" onclick="switchTab('pro')">👑 Открыть PRO</button>
        </div>
        <div id="hacksContent" style="display: none;">
            <div class="box">
                <h3 style="margin: 0 0 6px;">⏳ Цена в рабочем времени</h3>
                <p id="workHoursText" style="margin: 0; font-size: 14px;"></p>
            </div>
            <div class="box">
                <h3 style="margin: 0 0 8px;">💡 5 способов платить меньше</h3>
                <div class="hack-item"><b>1. Отменяйте триал сразу</b><br>
                <span style="font-size: 13px; color: var(--hint);">Доступ сохранится до конца срока.</span></div>
                <div class="hack-item"><b>2. Годовая оплата</b><br>
                <span style="font-size: 13px; color: var(--hint);">Экономит 15–25% бюджета.</span></div>
                <div class="hack-item"><b>3. Семейные тарифы</b><br>
                <span style="font-size: 13px; color: var(--hint);">Делите подписку на 3–4 аккаунта.</span></div>
                <div class="hack-item"><b>4. Apple ID / Google Play</b><br>
                <span style="font-size: 13px; color: var(--hint);">Проверьте скрытые списания в магазине.</span></div>
                <div class="hack-item"><b>5. Правило 30 дней</b><br>
                <span style="font-size: 13px; color: var(--hint);">Не открывали месяц — отключайте.</span></div>
            </div>
        </div>
    </div>

    <div id="screen-family" class="screen">
        <div id="familyLocked" class="lock-overlay">
            <h3>🔒 Семейный доступ на PRO</h3>
            <p style="font-size: 13px; color: var(--hint);">
                Подключите PRO, чтобы вести общий список подписок с близкими.
            </p>
            <button class="primary" onclick="switchTab('pro')">👑 Открыть PRO</button>
        </div>
        <div id="familyContent" style="display: none;">
            <div class="box">
                <h3 style="margin: 0 0 6px;">👨‍👩‍👧 Ваш семейный код</h3>
                <div id="familyCodeDisplay" style="font-size: 20px; font-weight: 800; text-align: center;">—</div>
            </div>
            <div class="box">
                <h3 style="margin: 0 0 6px;">🔗 Подключиться к семье</h3>
                <input type="text" id="joinCodeInput" placeholder="Введите код семьи">
                <button class="primary" onclick="joinFamily()">Подключиться</button>
            </div>
        </div>
    </div>

    <div id="screen-ref" class="screen">
        <div class="box" style="text-align: center;">
            <h3 style="margin: 0 0 6px;">👥 Приглашайте друзей</h3>
            <p style="font-size: 13px; color: var(--hint);">Приглашено: <b id="refCountText">0</b></p>
            <p style="font-size: 12px; color: var(--hint);">За каждых 5 друзей дарим +5 дней PRO!</p>
            <button class="primary" onclick="inviteFriend()">📨 Поделиться ссылкой</button>
        </div>
        <div class="box">
            <h3 style="margin: 0 0 8px;">🏆 Топ экономии</h3>
            <div id="leaderboardList" style="display: flex; flex-direction: column; gap: 8px;"></div>
        </div>
    </div>

    <div id="screen-pro" class="screen">
        <div class="box" style="text-align: center;">
            <h2 style="margin: 0 0 4px;">👑 AntiSub PRO</h2>
            <p style="font-size: 13px; color: var(--hint); margin: 0;">
                Полный контроль над подписками без ограничений
            </p>
        </div>

        <div class="box" style="font-size: 13px; line-height: 1.6;">
            <b>Что открывает PRO:</b>
            <div>✅ Безлимит подписок (на FREE — до 3)</div>
            <div>✅ Парсер подписок из SMS и выписки</div>
            <div>✅ Раздел «Анализ» и 5 схем экономии</div>
            <div>✅ Семейный доступ и золотая тема</div>
        </div>

        <div class="box">
            <div class="plan-card">
                <div>
                    <div style="font-weight: 700; font-size: 15px;">1 месяц</div>
                    <div style="font-size: 12px; color: var(--hint);">Доступ ко всем функциям</div>
                </div>
                <button class="primary" onclick="buyPro('month')">249 ₽</button>
            </div>

            <div class="plan-card best">
                <div>
                    <div>
                        <b style="font-size: 15px;">1 год</b>
                        <span class="plan-badge">ВЫГОДА 33% (1 000 ₽)</span>
                    </div>
                    <div style="font-size: 12px; color: var(--hint);">Всего 166 ₽/мес</div>
                </div>
                <button class="primary" onclick="buyPro('year')">2 000 ₽</button>
            </div>

            <div class="plan-card">
                <div>
                    <div style="font-weight: 700; font-size: 15px;">Навсегда</div>
                    <div style="font-size: 12px; color: var(--hint);">Пожизненный доступ</div>
                </div>
                <button class="primary" onclick="buyPro('forever')">4 990 ₽</button>
            </div>
        </div>
    </div>

    <div class="tab-bar">
        <button class="tab-btn active" id="tab-subs" onclick="switchTab('subs')">💳 Подписки</button>
        <button class="tab-btn" id="tab-analytics" onclick="switchTab('analytics')">📊 Анализ</button>
        <button class="tab-btn" id="tab-family" onclick="switchTab('family')">👨‍👩‍👧 Семья</button>
        <button class="tab-btn" id="tab-ref" onclick="switchTab('ref')">👥 Друзья</button>
        <button class="tab-btn" id="tab-pro" onclick="switchTab('pro')">👑 PRO</button>
    </div>
    <script>
        
        var botUsername = "__BOT_USERNAME__";
        var userId = 123456789;
        var userName = "Пользователь";
        var currentYearSum = 0;
        var currentSubCount = 0;
        var hasUnlimitedSubs = false;
        var p = new URLSearchParams(window.location.search);
if (p.get('uid')) userId = parseInt(p.get('uid'));

        try {
            var tg = window.Telegram && window.Telegram.WebApp;
            if (tg) {
                tg.expand();
                var u = tg.initDataUnsafe && tg.initDataUnsafe.user;
                if (u) {
                    userId = u.id;
                    userName = u.first_name || "Пользователь";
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
            for (var i = 0; i < screens.length; i++) {
                screens[i].classList.remove('active');
            }
            for (var j = 0; j < btns.length; j++) {
                btns[j].classList.remove('active');
            }
            document.getElementById('screen-' + tab).classList.add('active');
            document.getElementById('tab-' + tab).classList.add('active');
        }

        function renderChips() {
            var box = document.getElementById('quickChips');
            var html = '';
            for (var i = 0; i < presets.length; i++) {
                var p = presets[i];
                html += '<button class="chip" onclick="fillPreset(' + i + ')">';
                html += '+ ' + p.name + ' · ' + p.price + ' ₽</button>';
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
            if (!hasUnlimitedSubs) {
                if (confirm('Парсер SMS доступен только на PRO. Открыть PRO?')) {
                    switchTab('pro');
                }
                return;
            }
            var txt = document.getElementById('smsText').value.trim();
            if (!txt) return;
            var res = await fetch('/api/parse_sms', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, text: txt })
            });
            var data = await res.json();
            alert('Добавлено подписок: ' + (data.added || 0));
            document.getElementById('smsText').value = '';
            document.getElementById('smsBox').style.display = 'none';
            loadSubscriptions();
        }
        async function buyPro(plan) {
            try {
                var res = await fetch('/api/buy_pro', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: userId,
                        user_name: userName,
                        plan: plan
                    })
                });
                var data = await res.json();
                if (data.status === 'link_sent') {
                    alert('Ссылка для связи с администратором отправлена вам в чат с ботом! Закройте приложение, чтобы перейти к оплате.');
                    if (window.Telegram && window.Telegram.WebApp) {
                        window.Telegram.WebApp.close();
                    }
                } else {
                    alert('Не удалось отправить ссылку. Попробуйте позже.');
                }
            } catch (err) {
                alert('Ошибка оплаты: ' + err.message);
            }
        }

        function getManageUrl(name) {
            var n = name.toLowerCase();
            var h = 'https://';
            if (n.indexOf('яндекс') !== -1 || n.indexOf('плюс') !== -1)
                return h + 'plus.yandex.ru/my';
            if (n.indexOf('кинопоиск') !== -1)
                return h + 'www.kinopoisk.ru/myplus/';
            if (n.indexOf('телеграм') !== -1 || n.indexOf('telegram') !== -1)
                return h + 't.me/PremiumBot';
            if (n.indexOf('вк') !== -1 || n.indexOf('vk') !== -1)
                return h + 'https://vk.com';
            if (n.indexOf('сбер') !== -1 || n.indexOf('прайм') !== -1)
                return h + 'https://sberbank.com';
            if (n.indexOf('т-банк') !== -1 || n.indexOf('pro') !== -1)
                return h + 'www.tbank.ru/pro/';
            if (n.indexOf('озон') !== -1 || n.indexOf('ozon') !== -1)
                return h + 'www.ozon.ru/my/premium';
            if (n.indexOf('иви') !== -1 || n.indexOf('ivi') !== -1)
                return h + 'www.ivi.ru/profile/subscriptions';
            if (n.indexOf('окко') !== -1 || n.indexOf('okko') !== -1)
                return h + 'okko.tv/settings/subscriptions';
            if (n.indexOf('wink') !== -1 || n.indexOf('винк') !== -1)
                return h + 'wink.ru/profile/subscriptions';
            if (n.indexOf('мтс') !== -1 || n.indexOf('mts') !== -1)
                return h + 'premium.mts.ru/';
            if (n.indexOf('старт') !== -1 || n.indexOf('start') !== -1)
                return h + 'start.ru/settings';
            if (n.indexOf('премьер') !== -1 || n.indexOf('premier') !== -1)
                return h + 'premier.one/me/subscriptions';
            if (n.indexOf('литрес') !== -1 || n.indexOf('litres') !== -1)
                return h + 'www.litres.ru/pages/my_subscriptions/';
            if (n.indexOf('авито') !== -1 || n.indexOf('avito') !== -1)
                return h + 'www.avito.ru/profile/pro';
            if (n.indexOf('spotify') !== -1 || n.indexOf('спотифай') !== -1)
                return h + 'https://spotify.com';
            if (n.indexOf('apple') !== -1 || n.indexOf('icloud') !== -1)
                return h + 'https://apple.com';
            if (n.indexOf('youtube') !== -1 || n.indexOf('ютуб') !== -1)
                return h + 'https://google.com';
            var q = encodeURIComponent('как отключить подписку ' + name);
            return h + 'ya.ru/search/?text=' + q;
        }

        function manageSubscription(btn) {
            var name = btn.getAttribute('data-name') || '';
            var url = getManageUrl(name);
            var tg = window.Telegram && window.Telegram.WebApp;
            if (tg) {
                if (url.indexOf('https://t.me') === 0) tg.openTelegramLink(url);
                else tg.openLink(url);
            } else {
                window.open(url, '_blank');
            }
        }

     function shareStats() {
         var sumStr = currentYearSum.toLocaleString('ru-RU');
         var txt = 'Я трачу на подписки ' + sumStr + ' ₽ в год 😱 А сколько ты?';
         var link = 'https://t.me' + botUsername + '?start=ref_' + userId;
         var u = 'https://t.me/share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(txt); 
         var tg = window.Telegram && window.Telegram.WebApp;
         if (tg) tg.openTelegramLink(u);
         else window.open(u, '_blank');
     }

     function inviteFriend() {
         var txt = 'Трекер подписок в Telegram — напоминает отключить триал!';
         var link = 'https://t.me' + botUsername + '?start=ref_' + userId;
         var u = 'https://t.me/share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(txt);
         var tg = window.Telegram && window.Telegram.WebApp;
         if (tg) tg.openTelegramLink(u);
         else window.open(u, '_blank');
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
            var inp = document.getElementById('joinCodeInput');
            var code = inp.value.trim().toUpperCase();
            if (!code) return;
            var res = await fetch('/api/join_family', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, code: code })
            });
            var data = await res.json();
            if (data.status === 'ok') {
                alert('Вы подключились к семейному списку!');
                loadSubscriptions();
            } else {
                alert('Код не найден.');
            }
        }
        async function loadSubscriptions() {
            try {
                var url = '/api/subs?user_id=' + userId + '&name=' + encodeURIComponent(userName);
                var res = await fetch(url);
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
                        var card = '<div class="sub-item">';
                        card += '<div style="display: flex; justify-content: space-between; align-items: center;">';
                        card += '<div class="sub-info"><h4>' + sub.name + ' ' + badge + '</h4>';
                        card += '<span>Списание ' + sub.billing_day + '-го числа</span></div>';
                        card += '<span class="price">' + sub.price + ' ₽</span></div>';
                        card += '<div style="display: flex; justify-content: flex-end; gap: 8px; padding-top: 8px;">';
                        card += '<button data-name="' + cleanName + '" onclick="manageSubscription(this)" class="secondary">Управлять ↗</button>';
                        card += '<button class="del-btn" onclick="deleteSubscription(' + sub.id + ', ' + sub.price + ')">✕</button>';
                        card += '</div></div>';
                        list.innerHTML += card;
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
                currentSubCount = data.subscriptions ? data.subscriptions.length : 0;
                hasUnlimitedSubs = isPro;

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

                if (isPro) {
                    document.getElementById('themeToggleBtn').style.display = 'inline-block';
                    var savedTheme = localStorage.getItem('antisub_theme');
                    if (savedTheme !== 'light') document.body.classList.add('gold-theme');
                    document.getElementById('hacksLocked').style.display = 'none';
                    document.getElementById('hacksContent').style.display = 'block';
                    var hours = Math.round(currentYearSum / 500);
                    document.getElementById('workHoursText').innerText = 'Твои подписки стоят ' + currentYearSum.toLocaleString('ru-RU') + ' ₽ в год — это ~' + hours + ' рабочих часов.';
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
            if (!hasUnlimitedSubs && currentSubCount >= 3) {
                if (confirm('На FREE доступно до 3 подписок. Открыть вкладку PRO для безлимита?')) {
                    switchTab('pro');
                }
                return;
            }

            var name = document.getElementById('name').value.trim();
            var price = parseFloat(document.getElementById('price').value);
            var billing_day = parseInt(document.getElementById('day').value);
            var is_trial = document.getElementById('isTrial').checked ? 1 : 0;

            if (!name || isNaN(price) || isNaN(billing_day) || billing_day < 1 || billing_day > 31) {
                alert('Заполните название, цену и день списания (1–31)');
                return;
            }

            try {
                var res = await fetch('/api/subs', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: userId,
                        name: name,
                        price: price,
                        billing_day: billing_day,
                        is_trial: is_trial
                    })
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
            var msg = 'Вы отключили подписку? Добавить ' + (price * 12) + ' ₽/год в копилку?';
            var countAsSaved = confirm(msg);
            var url = '/api/subs/' + id + '?user_id=' + userId + '&saved=' + (countAsSaved ? price : 0);
            await fetch(url, { method: 'DELETE' });
            loadSubscriptions();
        }

        renderChips();
        loadSubscriptions();
    </script>
</body>
</html>"""

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS subscriptions ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
            "name TEXT NOT NULL, price REAL NOT NULL, billing_day INTEGER NOT NULL, "
            "is_trial INTEGER DEFAULT 0)"
        )
        await db.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "user_id INTEGER PRIMARY KEY, first_name TEXT, referrer_id INTEGER, "
            "ref_count INTEGER DEFAULT 0, pro_until TEXT, family_code TEXT, "
            "family_group TEXT, saved_month REAL DEFAULT 0)"
        )
        await db.commit()

async def ensure_user(db, user_id: int, first_name: str = "Пользователь"):
    cur = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    row = await cur.fetchone()
    if not row:
        code = secrets.token_hex(3).upper()
        await db.execute(
            "INSERT INTO users (user_id, first_name, ref_count, family_code, family_group, saved_month) "
            "VALUES (?, ?, 0, ?, ?, 0)",
            (user_id, first_name, code, code)
        )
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
            cand = int(args[1].replace("ref_", ""))
            if cand != user_id:
                ref_id = cand
        except ValueError:
            pass

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        exists = await cur.fetchone()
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
                    base_dt = datetime.now()
                    if r_row[1] and datetime.fromisoformat(r_row[1]) > base_dt:
                        base_dt = datetime.fromisoformat(r_row[1])
                    new_pro = (base_dt + timedelta(days=5)).isoformat()
                    await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_pro, ref_id))
                    bonus_msg = "\n👑 Начислен бонус: **+5 дней PRO**!"
                try:
                    await bot.send_message(
                        ref_id,
                        f"🎉 По твоей ссылке пришёл друг! Всего: **{new_count}**.{bonus_msg}",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
        await db.commit()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Мои подписки", web_app=WebAppInfo(url=f"{WEBAPP_URL}?uid={user_id}"
                                                                       ))]
    ])
    await message.answer(
        f"Привет, {first_name}! 👋\n\n"
        "Возьми все автосписания и пробные периоды под контроль за 30 секунд 👇",
        reply_markup=kb
    )
@dp.pre_checkout_query()
async def process_pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def process_successful_payment(message: types.Message):
    payload = message.successful_payment.invoice_payload
    user_id = message.from_user.id
    days_map = {
        "pro_month": (30, "1 месяц"),
        "pro_year": (365, "1 год"),
        "pro_forever": (36500, "Навсегда")
    }
    days, label = days_map.get(payload, (30, "1 месяц"))

    async with aiosqlite.connect(DB_PATH) as db:
        await ensure_user(db, user_id)
        cur = await db.execute("SELECT pro_until FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        base_dt = datetime.now()
        if row and row[0]:
            try:
                old_dt = datetime.fromisoformat(row[0])
                if old_dt > base_dt:
                    base_dt = old_dt
            except Exception:
                pass
        new_until = (base_dt + timedelta(days=days)).isoformat()
        await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_until, user_id))
        await db.commit()

    await message.answer(
        f"🎉 **Оплата прошла успешно!**\n\n"
        f"Вам активирован тариф **👑 AntiSub PRO ({label})**.\n"
        f"Откройте или обновите приложение — все ограничения сняты!",
        parse_mode="Markdown"
    )
    try:
        rub = message.successful_payment.total_amount // 100
        await bot.send_message(
            ADMIN_ID,
            f"💰 **Новая оплата PRO!**\nПользователь: `{user_id}`\nТариф: **{label}** ({rub} ₽)",
            parse_mode="Markdown"
        )
    except Exception:
        pass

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
        "• `/givepro ID дни` — выдать PRO",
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
        await call.message.edit_text(
            "🚨 **Вы уверены?** Это удалит всех пользователей, подписки и PRO-статусы!",
            parse_mode="Markdown", reply_markup=kb
        )
        await call.answer()
        return

    if call.data == "admin_reset_confirm":
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM subscriptions")
            await db.execute("DELETE FROM users")
            await db.commit()
        await call.answer("База данных очищена!", show_alert=True)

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
        "• `/givepro ID дни` — выдать PRO",
        parse_mode="Markdown",
        reply_markup=kb
    )
    await call.answer("Обновлено")

@dp.message(lambda m: m.text and m.text.startswith("/givepro ") and m.from_user.id == ADMIN_ID)
async def admin_give_pro(message: types.Message):
    parts = message.text.split()
    if len(parts) != 3:
        await message.answer("Формат: `/givepro ID дни`", parse_mode="Markdown")
        return
    try:
        target_id = int(parts[1])
        days = int(parts[2])
        new_until = (datetime.now() + timedelta(days=days)).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await ensure_user(db, target_id)
            await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_until, target_id))
            await db.commit()
        await message.answer(f"✅ Пользователю `{target_id}` выдан **PRO на {days} дн.**", parse_mode="Markdown")
        try:
            await bot.send_message(target_id, f"👑 Вам активирован статус **PRO на {days} дн.**!", parse_mode="Markdown")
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

@dp.message(lambda m: m.text == "/backup" and m.from_user.id == ADMIN_ID)
async def admin_backup(message: types.Message):
    if os.path.exists(DB_PATH):
        await message.answer_document(
            FSInputFile(DB_PATH),
            caption="💾 Резервная копия базы данных AntiSub"
        )
    else:
        await message.answer("Файл базы данных пока не создан.")
        
async def buy_pro_api(request):
    data = await request.json()
    user_id = int(data["user_id"])
    user_name = data.get("user_name", "Пользователь")
    plan = data.get("plan", "month")

    plans = {
        "month": (
            "1 месяц — 249 ₽",
            30,
            f"Здравствуйте, я хочу купить подписку PRO на месяц в вашем боте AntiSub за 249 руб (мой ID: {user_id})"
        ),
        "year": (
            "1 год — 2 000 ₽",
            365,
            f"Здравствуйте, я хочу купить подписку PRO на год в вашем боте AntiSub за 2 000 руб (мой ID: {user_id})"
        ),
        "forever": (
            "Навсегда — 4 990 ₽",
            36500,
            f"Здравствуйте, я хочу купить подписку PRO навсегда в вашем боте AntiSub за 4 990 руб (мой ID: {user_id})"
        )
    }
    label, days, prefill_text = plans.get(plan, plans["month"])
        dm_url = "https://t.me/" + "sm1let_kotost" + "?text=" + quote(prefill_text)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Написать @sm1let_kotost", url=dm_url)]
    ])

    try:
        await bot.send_message(
            user_id,
            f"👑 **Оформление AntiSub PRO ({label})**\n\n"
            "Нажмите кнопку ниже — откроется личный чат с администратором с уже готовым сообщением для оплаты и активации:",
            parse_mode="Markdown",
            reply_markup=kb
        )
        await bot.send_message(
            ADMIN_ID,
            f"🔔 Пользователь {user_name} (`{user_id}`) нажал оплату тарифа **{label}**.\n"
            f"Команда для выдачи после оплаты:\n`/givepro {user_id} {days}`",
            parse_mode="Markdown"
        )
        return web.json_response({"status": "link_sent"})
    except Exception:
        return web.json_response({"status": "error"}, status=500)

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
                "SELECT s.* FROM subscriptions s JOIN users u ON s.user_id = u.user_id "
                "WHERE u.family_group = ? ORDER BY s.billing_day ASC",
                (group,)
            )
            subs = [dict(row) for row in await cursor.fetchall()]

            l_cur = await db.execute(
                "SELECT first_name, saved_month FROM users WHERE saved_month > 0 "
                "ORDER BY saved_month DESC LIMIT 10"
            )
            leaders = [
                {"name": r["first_name"] or "Аноним", "saved": r["saved_month"] * 12}
                for r in await l_cur.fetchall()
            ]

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
        await db.execute(
            "INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) "
            "VALUES (?, ?, ?, ?, ?)",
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
                await db.execute(
                    "INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) "
                    "VALUES (?, ?, ?, ?, 0)",
                    (user_id, title, price, today_day)
                )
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
        if msk_now.hour >= 10 and last_notified_date != today_str:
            last_notified_date = today_str
            tomorrow_day = (msk_now + timedelta(days=1)).day
            async with aiosqlite.connect(DB_PATH) as db:
                db.row_factory = aiosqlite.Row
                cursor = await db.execute(
                    "SELECT s.*, u.family_group FROM subscriptions s "
                    "JOIN users u ON s.user_id = u.user_id WHERE s.billing_day = ?",
                    (tomorrow_day,)
                )
                rows = await cursor.fetchall()
                for row in rows:
                    prefix = "⚠️ ЗАВТРА ЗАКАНЧИВАЕТСЯ ПРОБНЫЙ ПЕРИОД!" if row["is_trial"] else "🔔 Напоминание о списании"
                    f_cur = await db.execute("SELECT user_id FROM users WHERE family_group = ?", (row["family_group"],))
                    for f_user in await f_cur.fetchall():
                        try:
                            await bot.send_message(
                                f_user["user_id"],
                                f"{prefix}\n\nЗавтра ({tomorrow_day}-го числа) спишется {row['price']} ₽ за **{row['name']}**.",
                                parse_mode="Markdown"
                            )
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
    app.router.add_post("/api/buy_pro", buy_pro_api)
    app.router.add_delete("/api/subs/{id}", delete_sub)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    asyncio.create_task(keep_alive())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
