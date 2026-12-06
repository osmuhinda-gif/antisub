import asyncio
import os
import re
import secrets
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
BOT_USERNAME_CACHE = "antisub_app_bot"
ADMIN_ID = 7212266417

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
        <div class="rank-badge" id="userRank">🌱 Новичок</div>
        <div class="pro-pill" id="proBadge" onclick="switchTab('pro')">FREE</div>
    </div>

    <!-- ЭКРАН 1: ГЛАВНАЯ -->
    <div id="screen-main" class="screen active">
        <div class="card-summary">
            <h2 id="totalMonth">0 ₽</h2>
            <p>Траты в месяц • Активно: <span id="activeCount">0</span></p>
            <div class="forecast-row">
                <div class="forecast-box">За год<b id="totalYear">0 ₽</b></div>
                <div class="forecast-box">Ближайшее<b id="nextPayment">—</b></div>
            </div>
            <button class="share-btn" onclick="shareStats()">📤 Поделиться статистикой</button>
        </div>

        <div class="saved-card">
            <span>💰 Сэкономлено на отменах:</span>
            <span id="savedAmount">0 ₽</span>
        </div>

        <div class="quick-scroll">
            <div class="chip" onclick="quickFill('Яндекс Плюс', 299, 30)">🎵 Яндекс Плюс</div>
            <div class="chip" onclick="quickFill('Telegram Premium', 299, 30)">✈️ TG Premium</div>
            <div class="chip" onclick="quickFill('Кинопоиск', 299, 30)">🎬 Кинопоиск</div>
            <div class="chip" onclick="quickFill('VK Музыка', 179, 30)">🎧 VK Музыка</div>
            <div class="chip" onclick="quickFill('iCloud 50 ГБ', 59, 30)">☁️ iCloud</div>
            <div class="chip" onclick="quickFill('VPN', 350, 30)">🛡️ VPN</div>
        </div>

        <div class="form-box">
            <input type="text" id="subName" placeholder="Название сервиса (например: Netflix)">
            <div class="row">
                <input type="number" id="subPrice" placeholder="Цена ₽">
                <input type="number" id="subDays" placeholder="Через дней" value="30">
            </div>
            <label class="checkbox-row">
                <input type="checkbox" id="subTrial"> Это пробный период (Trial)
            </label>
            <button class="primary" onclick="addSubscription()">+ Добавить подписку</button>
        </div>

        <div class="sub-list" id="subList"></div>
    </div>

    <!-- ЭКРАН 2: АНАЛИТИКА И СКАНЕР (PRO) -->
    <div id="screen-tools" class="screen">
        <div id="toolsLock" class="lock-overlay">
            <h3>🔒 Раздел для AntiSub PRO</h3>
            <p style="color: var(--hint); font-size: 13px;">Авто-поиск подписок по банковским SMS и умный прогноз трат доступны в PRO-версии.</p>
            <button class="primary" onclick="switchTab('pro')">Открыть PRO</button>
        </div>
        <div id="toolsContent" style="display:none;">
            <div class="box">
                <h4 style="margin:0;">📲 Парсер SMS от банка</h4>
                <textarea id="smsText" rows="4" placeholder="Вставьте текст SMS о списании, например: Spisanie 299 RUB YANDEX.PLUS..."></textarea>
                <button class="primary" onclick="parseSms()">Распознать и добавить</button>
            </div>
        </div>
    </div>

    <!-- ЭКРАН 3: ЛАЙФХАКИ -->
    <div id="screen-hacks" class="screen">
        <div class="box">
            <div class="hack-item">
                <b>💡 Как не платить за продление Trial</b>
                <p style="font-size:13px; color:var(--hint); margin:4px 0 0;">Отменяйте подписку в настройках Apple ID / Google Play сразу после оформления — доступ останется до конца пробного срока.</p>
            </div>
            <div class="hack-item">
                <b>💳 Виртуальная карта для подписок</b>
                <p style="font-size:13px; color:var(--hint); margin:4px 0 0;">Заведите отдельную виртуальную карту с лимитом 1 ₽ — сервисы не смогут списать деньги молча.</p>
            </div>
            <div class="hack-item">
                <b>👨‍👩‍👧‍👦 Семейные тарифы</b>
                <p style="font-size:13px; color:var(--hint); margin:4px 0 0;">Яндекс Плюс, YouTube и Spotify в семейном доступе обходятся в 3–4 раза дешевле на человека.</p>
            </div>
        </div>
    </div>

    <!-- ЭКРАН 4: PRO ТАРИФ -->
    <div id="screen-pro" class="screen">
        <div class="box">
            <h3 style="margin:0;">👑 AntiSub PRO</h3>
            <p style="font-size:13px; color:var(--hint); margin:0;">
                • Безлимит на количество подписок (в Free до 3)<br>
                • Парсер банковских SMS в один клик<br>
                • Эксклюзивная тёмно-золотая тема (Gold Theme)<br>
                • Уведомления в Telegram за 3 дня и 1 день до списания
            </p>
            <button class="secondary" onclick="toggleGoldTheme()">🎨 Переключить Gold-тему</button>
            <button class="primary" id="buyProBtn" onclick="buyPro()">Активировать PRO за Stars ⭐</button>
        </div>
    </div>

    <!-- НИЖНЕЕ МЕНЮ -->
    <div class="tab-bar">
        <button class="tab-btn active" id="tab-main" onclick="switchTab('main')">📋 Подписки</button>
        <button class="tab-btn" id="tab-tools" onclick="switchTab('tools')">📲 SMS-скан</button>
        <button class="tab-btn" id="tab-hacks" onclick="switchTab('hacks')">💡 Лайфхаки</button>
        <button class="tab-btn" id="tab-pro" onclick="switchTab('pro')">👑 PRO</button>
    </div>
    <script>
        const tg = window.Telegram.WebApp;
        tg.ready();
        tg.expand();

        const initData = tg.initData || "";
        let appState = { is_pro: false, saved_total: 0, subs: [] };

        function apiHeaders() {
            return {
                "Content-Type": "application/json",
                "X-Telegram-Init-Data": initData
            };
        }

        function switchTab(name) {
            document.querySelectorAll(".screen").forEach(s => s.classList.remove("active"));
            document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
            document.getElementById("screen-" + name).classList.add("active");
            document.getElementById("tab-" + name).classList.add("active");
            if (tg.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        function quickFill(name, price, days) {
            document.getElementById("subName").value = name;
            document.getElementById("subPrice").value = price;
            document.getElementById("subDays").value = days;
            if (tg.HapticFeedback) tg.HapticFeedback.impactOccurred("light");
        }

        function updateRank(saved) {
            const el = document.getElementById("userRank");
            if (saved >= 10000) el.textContent = "👑 Мастер экономии";
            else if (saved >= 3000) el.textContent = "🛡️ Охотник за списаниями";
            else if (saved >= 500) el.textContent = "⚡ Бережливый";
            else el.textContent = "🌱 Новичок";
        }

        function renderApp() {
            const proBadge = document.getElementById("proBadge");
            const toolsLock = document.getElementById("toolsLock");
            const toolsContent = document.getElementById("toolsContent");

            if (appState.is_pro) {
                proBadge.textContent = "👑 PRO";
                toolsLock.style.display = "none";
                toolsContent.style.display = "block";
                document.getElementById("buyProBtn").textContent = "✅ PRO уже активен";
                document.getElementById("buyProBtn").disabled = true;
            } else {
                proBadge.textContent = "FREE";
                toolsLock.style.display = "block";
                toolsContent.style.display = "none";
            }

            let monthSum = 0;
            let minDays = null;
            const list = document.getElementById("subList");
            list.innerHTML = "";

            if (!appState.subs.length) {
                list.innerHTML = `<div style="text-align:center; color:var(--hint); padding:20px; font-size:13px;">Пока нет активных подписок. Добавьте первую выше ☝️</div>`;
            }

            appState.subs.forEach(sub => {
                monthSum += Number(sub.price);
                if (minDays === null || sub.days_left < minDays) {
                    minDays = sub.days_left;
                }

                const trialBadge = sub.is_trial ? `<span class="badge-trial">TRIAL</span>` : "";
                const daysText = sub.days_left <= 0 ? "Сегодня!" : `Через ${sub.days_left} дн.`;

                const item = document.createElement("div");
                item.className = "sub-item";
                item.innerHTML = `
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div class="sub-info">
                            <h4>${sub.name} ${trialBadge}</h4>
                            <span>Списание: ${daysText} (${sub.next_date})</span>
                        </div>
                        <div style="display:flex; align-items:center; gap:10px;">
                            <div class="price">${sub.price} ₽</div>
                            <button class="del-btn" title="Отменить и записать в экономию" onclick="cancelSub(${sub.id}, ${sub.price})">✕</button>
                        </div>
                    </div>
                `;
                list.appendChild(item);
            });

            document.getElementById("totalMonth").textContent = Math.round(monthSum) + " ₽";
            document.getElementById("totalYear").textContent = Math.round(monthSum * 12) + " ₽";
            document.getElementById("activeCount").textContent = appState.subs.length;
            document.getElementById("nextPayment").textContent = minDays === null ? "—" : (minDays <= 0 ? "Сегодня" : minDays + " дн.");
            document.getElementById("savedAmount").textContent = Math.round(appState.saved_total) + " ₽";
            updateRank(appState.saved_total);
        }

        async function loadData() {
            try {
                const res = await fetch("/api/state", { headers: apiHeaders() });
                if (res.ok) {
                    appState = await res.json();
                    renderApp();
                }
            } catch (e) {
                console.error(e);
            }
        }

        async function addSubscription() {
            const name = document.getElementById("subName").value.trim();
            const price = parseFloat(document.getElementById("subPrice").value);
            const days = parseInt(document.getElementById("subDays").value || "30", 10);
            const is_trial = document.getElementById("subTrial").checked;

            if (!name || isNaN(price) || price < 0) {
                tg.showAlert("Укажите название и корректную цену подписки.");
                return;
            }

            const res = await fetch("/api/subs", {
                method: "POST",
                headers: apiHeaders(),
                body: JSON.stringify({ name, price, days, is_trial })
            });
            const data = await res.json();

            if (!res.ok) {
                if (data.error === "LIMIT_REACHED") {
                    tg.showConfirm("В бесплатной версии доступно до 3 подписок. Открыть PRO без ограничений?", (ok) => {
                        if (ok) switchTab("pro");
                    });
                } else {
                    tg.showAlert(data.error || "Ошибка добавления");
                }
                return;
            }

            document.getElementById("subName").value = "";
            document.getElementById("subPrice").value = "";
            document.getElementById("subTrial").checked = false;
            if (tg.HapticFeedback) tg.HapticFeedback.notificationOccurred("success");
            await loadData();
        }

        async function cancelSub(subId, price) {
            tg.showConfirm(`Отменить подписку и добавить ${price} ₽ в копилку сэкономленного?`, async (ok) => {
                if (!ok) return;
                const res = await fetch(`/api/subs/${subId}`, {
                    method: "DELETE",
                    headers: apiHeaders()
                });
                if (res.ok) {
                    if (tg.HapticFeedback) tg.HapticFeedback.notificationOccurred("success");
                    await loadData();
                }
            });
        }

        async function parseSms() {
            const text = document.getElementById("smsText").value.trim();
            if (!text) return;

            const res = await fetch("/api/parse_sms", {
                method: "POST",
                headers: apiHeaders(),
                body: JSON.stringify({ text })
            });
            const data = await res.json();
            if (res.ok && data.name) {
                document.getElementById("subName").value = data.name;
                document.getElementById("subPrice").value = data.price;
                document.getElementById("subDays").value = 30;
                document.getElementById("smsText").value = "";
                switchTab("main");
                tg.showAlert(`Распознано: ${data.name} (${data.price} ₽). Проверьте и нажмите «Добавить».`);
            } else {
                tg.showAlert(data.error || "Не удалось распознать сумму или сервис из SMS.");
            }
        }

        function toggleGoldTheme() {
            if (!appState.is_pro) {
                tg.showAlert("Gold-тема доступна только владельцам AntiSub PRO 👑");
                return;
            }
            document.body.classList.toggle("gold-theme");
            localStorage.setItem("antisub_gold", document.body.classList.contains("gold-theme") ? "1" : "0");
        }

        async function buyPro() {
            const res = await fetch("/api/create_invoice", {
                method: "POST",
                headers: apiHeaders()
            });
            const data = await res.json();
            if (res.ok && data.invoice_link) {
                tg.openInvoice(data.invoice_link, async (status) => {
                    if (status === "paid") {
                        tg.showAlert("🎉 Поздравляем! AntiSub PRO активирован!");
                        await loadData();
                    }
                });
            } else {
                tg.showAlert(data.error || "Не удалось создать счёт на оплату.");
            }
        }

        function shareStats() {
            const month = document.getElementById("totalMonth").textContent;
            const saved = document.getElementById("savedAmount").textContent;
            const text = `Я контролирую свои подписки в AntiSub: трачу ${month}/мес и уже сэкономил ${saved} на отменах! 💸`;
            const shareUrl = `https://t.me{encodeURIComponent("https://t.me")}&text=${encodeURIComponent(text)}`;
            tg.openTelegramLink(shareUrl);
        }

        if (localStorage.getItem("antisub_gold") === "1") {
            document.body.classList.add("gold-theme");
        }
        loadData();
    </script>
</body>
</html>
"""
import hmac
import hashlib
import json
from urllib.parse import parse_qsl

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                is_pro INTEGER DEFAULT 0,
                saved_total REAL DEFAULT 0,
                created_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                next_date TEXT NOT NULL,
                is_trial INTEGER DEFAULT 0,
                notified_3d INTEGER DEFAULT 0,
                notified_1d INTEGER DEFAULT 0,
                created_at TEXT
            )
        """)
        await db.commit()

async def get_or_create_user(user_id: int, username: str = "", full_name: str = ""):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id, is_pro, saved_total FROM users WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
        if row:
            if username or full_name:
                await db.execute(
                    "UPDATE users SET username = COALESCE(NULLIF(?, ''), username), full_name = COALESCE(NULLIF(?, ''), full_name) WHERE user_id = ?",
                    (username, full_name, user_id)
                )
                await db.commit()
            return {"user_id": row[0], "is_pro": bool(row[1]), "saved_total": float(row[2] or 0)}
        now = datetime.now(timezone.utc).isoformat()
        await db.execute(
            "INSERT INTO users (user_id, username, full_name, is_pro, saved_total, created_at) VALUES (?, ?, ?, 0, 0, ?)",
            (user_id, username, full_name, now)
        )
        await db.commit()
        return {"user_id": user_id, "is_pro": False, "saved_total": 0.0}

def verify_telegram_init_data(init_data: str) -> dict | None:
    if not init_data or not BOT_TOKEN:
        return None
    try:
        parsed = dict(parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        return None
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        return None

    user_raw = parsed.get("user")
    if not user_raw:
        return None
    try:
        return json.loads(user_raw)
    except json.JSONDecodeError:
        return None

async def get_auth_user(request: web.Request) -> dict | None:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    tg_user = verify_telegram_init_data(init_data)
    if not tg_user or "id" not in tg_user:
        return None
    uid = int(tg_user["id"])
    uname = tg_user.get("username", "")
    fname = f"{tg_user.get('first_name', '')} {tg_user.get('last_name', '')}".strip()
    return await get_or_create_user(uid, uname, fname)

async def handle_index(request: web.Request):
    return web.Response(text=HTML_PAGE, content_type="text/html")

async def handle_get_state(request: web.Request):
    user = await get_auth_user(request)
    if not user:
        return web.json_response({"error": "Unauthorized"}, status=401)

    today = datetime.now(timezone.utc).date()
    subs = []
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, name, price, next_date, is_trial FROM subscriptions WHERE user_id = ? ORDER BY next_date ASC",
            (user["user_id"],)
        ) as cur:
            rows = await cur.fetchall()
            for r in rows:
                try:
                    nd = datetime.strptime(r[3], "%Y-%m-%d").date()
                    days_left = (nd - today).days
                except ValueError:
                    days_left = 0
                subs.append({
                    "id": r[0],
                    "name": r[1],
                    "price": r[2],
                    "next_date": r[3],
                    "is_trial": bool(r[4]),
                    "days_left": days_left
                })

    return web.json_response({
        "is_pro": user["is_pro"] or (user["user_id"] == ADMIN_ID),
        "saved_total": user["saved_total"],
        "subs": subs
    })

async def handle_add_sub(request: web.Request):
    user = await get_auth_user(request)
    if not user:
        return web.json_response({"error": "Unauthorized"}, status=401)

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    name = str(data.get("name", "")).strip()[:60]
    try:
        price = float(data.get("price", 0))
        days = int(data.get("days", 30))
    except (ValueError, TypeError):
        return web.json_response({"error": "Неверные числовые данные"}, status=400)

    is_trial = 1 if data.get("is_trial") else 0
    if not name or price < 0 or days < 0 or days > 3650:
        return web.json_response({"error": "Проверьте название, цену и количество дней"}, status=400)

    is_pro = user["is_pro"] or (user["user_id"] == ADMIN_ID)
    async with aiosqlite.connect(DB_PATH) as db:
        if not is_pro:
            async with db.execute("SELECT COUNT(*) FROM subscriptions WHERE user_id = ?", (user["user_id"],)) as cur:
                count = (await cur.fetchone())[0]
            if count >= 3:
                return web.json_response({"error": "LIMIT_REACHED"}, status=403)

        next_date = (datetime.now(timezone.utc).date() + timedelta(days=days)).strftime("%Y-%m-%d")
        now = datetime.now(timezone.utc).isoformat()
        await db.execute(
            "INSERT INTO subscriptions (user_id, name, price, next_date, is_trial, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user["user_id"], name, price, next_date, is_trial, now)
        )
        await db.commit()

    return web.json_response({"ok": True})

async def handle_delete_sub(request: web.Request):
    user = await get_auth_user(request)
    if not user:
        return web.json_response({"error": "Unauthorized"}, status=401)

    try:
        sub_id = int(request.match_info["sub_id"])
    except ValueError:
        return web.json_response({"error": "Invalid ID"}, status=400)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT price FROM subscriptions WHERE id = ? AND user_id = ?",
            (sub_id, user["user_id"])
        ) as cur:
            row = await cur.fetchone()

        if not row:
            return web.json_response({"error": "Подписка не найдена"}, status=404)

        price = float(row[0] or 0)
        await db.execute("DELETE FROM subscriptions WHERE id = ? AND user_id = ?", (sub_id, user["user_id"]))
        await db.execute("UPDATE users SET saved_total = saved_total + ? WHERE user_id = ?", (price, user["user_id"]))
        await db.commit()

    return web.json_response({"ok": True})


PRO_PRICE_STARS = 150

KNOWN_SERVICES = {
    "yandex": "Яндекс Плюс",
    "kinopoisk": "Кинопоиск",
    "vk": "VK Музыка",
    "telegram": "Telegram Premium",
    "apple": "Apple / iCloud",
    "icloud": "iCloud",
    "netflix": "Netflix",
    "spotify": "Spotify",
    "youtube": "YouTube Premium",
    "okko": "Okko",
    "ivi": "Иви",
    "wink": "Wink",
    "sber": "СберПрайм",
    "tinkoff": "Т-Банк Pro",
    "mts": "МТС Premium",
    "ozon": "Ozon Premium",
    "chatgpt": "ChatGPT Plus",
    "openai": "OpenAI"
}

async def handle_parse_sms(request: web.Request):
    user = await get_auth_user(request)
    if not user:
        return web.json_response({"error": "Unauthorized"}, status=401)

    is_pro = user["is_pro"] or (user["user_id"] == ADMIN_ID)
    if not is_pro:
        return web.json_response({"error": "Доступно только в AntiSub PRO"}, status=403)

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    text = str(data.get("text", "")).strip()
    if not text:
        return web.json_response({"error": "Пустой текст SMS"}, status=400)

    price_match = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(?:RUB|Р|₽|руб)", text, re.IGNORECASE)
    if not price_match:
        price_match = re.search(r"(?:покупка|списание|оплата|spisanie|pokupka)[^\d]{0,15}(\d+(?:[.,]\d{1,2})?)", text, re.IGNORECASE)

    if not price_match:
        return web.json_response({"error": "Не найдена сумма списания в SMS"}, status=400)

    price = float(price_match.group(1).replace(",", "."))
    lower_text = text.lower()
    detected_name = None

    for key, title in KNOWN_SERVICES.items():
        if key in lower_text:
            detected_name = title
            break

    if not detected_name:
        merchant_match = re.search(r"(?:RUB|Р|₽|руб)\.?\s+([A-Za-z0-9._*-]{3,30})", text, re.IGNORECASE)
        if merchant_match:
            detected_name = merchant_match.group(1).strip(".*- ")
        else:
            detected_name = "Подписка из SMS"

    return web.json_response({"name": detected_name, "price": price})

async def handle_create_invoice(request: web.Request):
    user = await get_auth_user(request)
    if not user:
        return web.json_response({"error": "Unauthorized"}, status=401)

    try:
        invoice_link = await bot.create_invoice_link(
            title="AntiSub PRO 👑",
            description="Безлимит подписок, парсер банковских SMS, Gold-тема и приоритетные напоминания навсегда.",
            payload=f"pro_upgrade:{user['user_id']}",
            currency="XTR",
            prices=[types.LabeledPrice(label="AntiSub PRO (Навсегда)", amount=PRO_PRICE_STARS)]
        )
        return web.json_response({"invoice_link": invoice_link})
    except Exception as e:
        return web.json_response({"error": f"Ошибка создания счёта: {e}"}, status=500)

@dp.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: types.PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@dp.message(lambda message: message.successful_payment is not None)
async def process_successful_payment(message: types.Message):
    payload = message.successful_payment.invoice_payload
    if payload.startswith("pro_upgrade:"):
        uid = message.from_user.id
        await get_or_create_user(uid, message.from_user.username or "", message.from_user.full_name or "")
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET is_pro = 1 WHERE user_id = ?", (uid,))
            await db.commit()
        await message.answer(
            "🎉 <b>Оплата прошла успешно!</b>\n\n"
            "Статус <b>AntiSub PRO 👑</b> активирован навсегда. Откройте приложение, чтобы пользоваться безлимитом и SMS-сканером!",
            parse_mode="HTML"
        )
from aiogram.filters import Command

def get_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📱 Открыть AntiSub", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user = message.from_user
    await get_or_create_user(user.id, user.username or "", user.full_name or "")
    await message.answer(
        f"👋 Привет, <b>{user.first_name}</b>!\n\n"
        "<b>AntiSub</b> поможет взять под контроль все платные подписки и пробные периоды (Trial), "
        "чтобы сервисы не списывали деньги втихую.\n\n"
        "• Учёт трат за месяц и год\n"
        "• Напоминания за 3 дня и 1 день до списания\n"
        "• Копилка сэкономленных средств\n\n"
        "Нажми кнопку ниже, чтобы открыть трекер 👇",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )

@dp.message(Command("my"))
async def cmd_my_subs(message: types.Message):
    uid = message.from_user.id
    await get_or_create_user(uid, message.from_user.username or "", message.from_user.full_name or "")
    today = datetime.now(timezone.utc).date()

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT name, price, next_date, is_trial FROM subscriptions WHERE user_id = ? ORDER BY next_date ASC",
            (uid,)
        ) as cur:
            rows = await cur.fetchall()

    if not rows:
        await message.answer(
            "У тебя пока нет добавленных подписок. Открой приложение, чтобы добавить первую 👇",
            reply_markup=get_main_keyboard()
        )
        return

    lines = ["📋 <b>Твои активные подписки:</b>\n"]
    total = 0.0
    for name, price, next_date, is_trial in rows:
        total += float(price)
        try:
            nd = datetime.strptime(next_date, "%Y-%m-%d").date()
            days_left = (nd - today).days
            days_str = "сегодня!" if days_left <= 0 else f"через {days_left} дн."
        except ValueError:
            days_str = next_date
        trial_tag = " [TRIAL]" if is_trial else ""
        lines.append(f"• <b>{name}</b>{trial_tag} — {price:g} ₽ ({days_str})")

    lines.append(f"\n💸 <b>Итого в месяц:</b> {total:g} ₽")
    await message.answer("\n".join(lines), reply_markup=get_main_keyboard(), parse_mode="HTML")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "ℹ️ <b>Справка по AntiSub</b>\n\n"
        "/start — главное меню и запуск приложения\n"
        "/my — список активных подписок в чате\n"
        "/help — эта справка\n\n"
        "Бот автоматически пришлёт уведомление за 3 дня и за 1 день до даты списания любой подписки.",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            total_users = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM users WHERE is_pro = 1") as cur:
            pro_users = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*), COALESCE(SUM(price), 0) FROM subscriptions") as cur:
            subs_count, subs_sum = await cur.fetchone()
        async with db.execute("SELECT COALESCE(SUM(saved_total), 0) FROM users") as cur:
            total_saved = (await cur.fetchone())[0]

    await message.answer(
        "🛠 <b>Админ-панель AntiSub</b>\n\n"
        f"👥 Всего пользователей: <b>{total_users}</b>\n"
        f"👑 PRO-пользователей: <b>{pro_users}</b>\n"
        f"📋 Активных подписок: <b>{subs_count}</b> (на {subs_sum:,.0f} ₽/мес)\n"
        f"💰 Сэкономлено юзерами: <b>{total_saved:,.0f} ₽</b>\n\n"
        "<b>Команды:</b>\n"
        "• <code>/send Текст рассылки</code> — отправить сообщение всем\n"
        "• <code>/givepro 123456789</code> — выдать PRO навсегда\n"
        "• <code>/givepro 123456789 0</code> — забрать PRO",
        parse_mode="HTML"
    )

@dp.message(Command("givepro"))
async def cmd_givepro(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("⚠️ Формат: <code>/givepro USER_ID</code> (или <code>/givepro USER_ID 0</code> для снятия)", parse_mode="HTML")
        return

    target_id = int(parts[1])
    status = 0 if (len(parts) >= 3 and parts[2] == "0") else 1

    await get_or_create_user(target_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_pro = ? WHERE user_id = ?", (status, target_id))
        await db.commit()

    if status == 1:
        await message.answer(f"✅ Пользователю <code>{target_id}</code> выдан статус <b>AntiSub PRO 👑</b>.", parse_mode="HTML")
        try:
            await bot.send_message(
                target_id,
                "🎁 Администратор активировал для вас <b>AntiSub PRO 👑</b> навсегда! Перезапустите приложение, чтобы открыть все функции.",
                parse_mode="HTML"
            )
        except Exception:
            pass
    else:
        await message.answer(f"ℹ️ У пользователя <code>{target_id}</code> снят статус PRO.", parse_mode="HTML")

@dp.message(Command("send"))
async def cmd_send_broadcast(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    text = message.text.partition(" ")[2].strip()
    if not text:
        await message.answer("⚠️ Укажите текст рассылки после команды:\n<code>/send Привет! Обновили трекер подписок.</code>", parse_mode="HTML")
        return

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id FROM users") as cur:
            rows = await cur.fetchall()

    status_msg = await message.answer(f"⏳ Начинаю рассылку по {len(rows)} пользователям...")
    sent = 0
    failed = 0

    for (uid,) in rows:
        try:
            await bot.send_message(uid, text, parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    await status_msg.edit_text(
        f"✅ <b>Рассылка завершена!</b>\n\n"
        f"📨 Доставлено: <b>{sent}</b>\n"
        f"🚫 Ошибок/блокировок: <b>{failed}</b>",
        parse_mode="HTML"
    )

async def notification_worker():
    while True:
        try:
            today = datetime.now(timezone.utc).date()
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT id, user_id, name, price, next_date, is_trial, notified_3d, notified_1d FROM subscriptions"
                ) as cur:
                    rows = await cur.fetchall()

                for sub_id, uid, name, price, next_date_str, is_trial, n3, n1 in rows:
                    try:
                        nd = datetime.strptime(next_date_str, "%Y-%m-%d").date()
                    except ValueError:
                        continue

                    days_left = (nd - today).days

                    if days_left == 3 and not n3:
                        try:
                            tag = " (пробный период)" if is_trial else ""
                            await bot.send_message(
                                uid,
                                f"⏳ <b>Напоминание AntiSub:</b> через <b>3 дня</b> ({next_date_str}) "
                                f"запланировано списание <b>{price:g} ₽</b> за <b>{name}</b>{tag}.\n\n"
                                "Если сервис больше не нужен — самое время отменить подписку!",
                                parse_mode="HTML"
                            )
                            await db.execute("UPDATE subscriptions SET notified_3d = 1 WHERE id = ?", (sub_id,))
                        except Exception:
                            pass

                    elif days_left == 1 and not n1:
                        try:
                            tag = " ⚠️ <b>Заканчивается Trial!</b>" if is_trial else ""
                            await bot.send_message(
                                uid,
                                f"🚨 <b>Завтра списание!</b> ({next_date_str}){tag}\n"
                                f"Сервис: <b>{name}</b>\n"
                                f"Сумма: <b>{price:g} ₽</b>\n\n"
                                "Отмените подписку в настройках сервиса сегодня, чтобы не потерять деньги.",
                                parse_mode="HTML"
                            )
                            await db.execute("UPDATE subscriptions SET notified_1d = 1 WHERE id = ?", (sub_id,))
                        except Exception:
                            pass

                    elif days_left < 0:
                        new_nd = (nd + timedelta(days=30)).strftime("%Y-%m-%d")
                        await db.execute(
                            "UPDATE subscriptions SET next_date = ?, notified_3d = 0, notified_1d = 0 WHERE id = ?",
                            (new_nd, sub_id)
                        )

                await db.commit()
        except Exception as e:
            print(f"[Worker Error] {e}")

        await asyncio.sleep(3600)

async def main():
    if not BOT_TOKEN:
        raise RuntimeError("Не задана переменная окружения BOT_TOKEN!")

    await init_db()

    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/state", handle_get_state)
    app.router.add_post("/api/subs", handle_add_sub)
    app.router.add_delete("/api/subs/{sub_id}", handle_delete_sub)
    app.router.add_post("/api/parse_sms", handle_parse_sms)
    app.router.add_post("/api/create_invoice", handle_create_invoice)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"WebApp server started on port {PORT}")

    worker_task = asyncio.create_task(notification_worker())
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot)
    finally:
        worker_task.cancel()
        await runner.cleanup()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
