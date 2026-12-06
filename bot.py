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
    FSInputFile
)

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
            --bg: #0a0a0c;
            --card: #141417;
            --card-2: #1c1c21;
            --border: rgba(255, 255, 255, 0.08);
            --text: #ffffff;
            --hint: #8e8e93;
            --accent: #f59e0b;
            --green: #10b981;
        }
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; -webkit-tap-highlight-color: transparent; }
        body {
            background: var(--bg);
            background-image: radial-gradient(rgba(255,255,255,0.12) 1px, transparent 0);
            background-size: 36px 36px;
            color: var(--text);
            margin: 0;
            padding: 12px 14px 88px;
        }
        #splash {
            position: fixed; inset: 0; background: #070709; z-index: 9999;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            transition: opacity 0.4s ease;
        }
        .splash-logo {
            width: 110px; height: 110px; border-radius: 26px;
            background: linear-gradient(145deg, #1f1f24, #0f0f12);
            border: 1px solid rgba(255,255,255,0.15);
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            box-shadow: 0 12px 40px rgba(0,0,0,0.8);
            animation: popIn 0.5s ease;
        }
        @keyframes popIn { from { transform: scale(0.85); opacity: 0; } to { transform: scale(1); opacity: 1; } }
        .splash-bar { width: 130px; height: 3px; background: rgba(255,255,255,0.15); border-radius: 4px; margin-top: 22px; overflow: hidden; }
        .splash-fill { width: 0%; height: 100%; background: #fff; animation: loadBar 1.1s ease forwards; }
        @keyframes loadBar { to { width: 100%; } }
        .top-bar {
            display: flex; justify-content: space-between; align-items: center;
            margin-bottom: 14px;
        }
        .brand-title {
            display: flex; align-items: center; gap: 8px;
            font-size: 20px; font-weight: 800; letter-spacing: -0.3px;
        }
        .currency-toggle {
            display: flex; background: var(--card-2); border: 1px solid var(--border);
            border-radius: 20px; padding: 2px;
        }
        .cur-btn {
            background: none; border: none; color: var(--hint);
            width: 28px; height: 26px; border-radius: 16px;
            font-size: 13px; font-weight: 700; cursor: pointer;
        }
        .cur-btn.active { background: #ffffff; color: #000000; }

        .hero-banner {
            position: relative; border-radius: 20px; overflow: hidden;
            padding: 16px; margin-bottom: 12px; min-height: 155px;
            display: flex; flex-direction: column; justify-content: space-between;
            background: linear-gradient(135deg, #2e1065 0%, #1e1b4b 50%, #09090b 100%);
            background-size: cover; background-position: center;
            border: 1px solid var(--border);
        }
        .hero-overlay {
            position: absolute; inset: 0;
            background: linear-gradient(180deg, rgba(0,0,0,0.25) 0%, rgba(0,0,0,0.78) 100%);
        }
        .hero-top, .hero-bottom { position: relative; z-index: 2; }
        .hero-top { display: flex; justify-content: space-between; align-items: center; }
        .glass-btn {
            background: rgba(20, 20, 23, 0.72); backdrop-filter: blur(8px);
            border: 1px solid rgba(255,255,255,0.16); color: #fff;
            padding: 6px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; cursor: pointer;
        }
        .hero-amount { font-size: 34px; font-weight: 800; margin: 2px 0; letter-spacing: -0.5px; }
        .hero-sub { font-size: 12px; color: rgba(255,255,255,0.75); }

        .bento-grid {
            display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px;
        }
        .bento-card {
            background: var(--card); border: 1px solid var(--border);
            border-radius: 18px; padding: 13px; display: flex; flex-direction: column;
            justify-content: space-between; min-height: 104px; cursor: pointer;
        }
        .bento-head { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; }
        .bento-icon {
            width: 30px; height: 30px; border-radius: 10px;
            display: flex; align-items: center; justify-content: center; font-size: 15px;
        }
        .bento-tag {
            font-size: 10px; font-weight: 800; padding: 2px 6px; border-radius: 6px;
            background: rgba(245, 158, 11, 0.18); color: #fbbf24;
        }
        .bento-title { font-size: 12px; color: var(--hint); margin-bottom: 3px; }
        .bento-val { font-size: 17px; font-weight: 800; color: #fff; }
        .bento-desc { font-size: 11px; color: var(--hint); margin-top: 2px; }

        .saved-strip {
            background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.25);
            border-radius: 14px; padding: 11px 14px; margin-bottom: 16px;
            display: flex; justify-content: space-between; align-items: center;
            font-size: 13px; font-weight: 700; color: #34d399;
        }

        .quick-scroll { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 6px; margin-bottom: 12px; }
        .quick-scroll::-webkit-scrollbar { display: none; }
        .chip {
            background: var(--card); color: #fff; border: 1px solid var(--border);
            padding: 8px 13px; border-radius: 20px; font-size: 12px; white-space: nowrap; cursor: pointer;
        }
        .card-box {
            background: var(--card); border: 1px solid var(--border);
            border-radius: 18px; padding: 15px; margin-bottom: 14px;
            display: flex; flex-direction: column; gap: 10px;
        }
        input, textarea {
            width: 100%; padding: 12px; border-radius: 12px;
            border: 1px solid var(--border); background: var(--card-2);
            color: #fff; font-size: 14px; outline: none;
        }
        .row { display: flex; gap: 8px; }
        .btn-white {
            background: #ffffff; color: #000000; border: none;
            padding: 13px; border-radius: 12px; font-size: 14px; font-weight: 700; cursor: pointer;
        }
        .btn-dark {
            background: var(--card-2); color: #fff; border: 1px solid var(--border);
            padding: 12px; border-radius: 12px; font-size: 13px; font-weight: 600; cursor: pointer;
        }

        .sub-item {
            background: var(--card); border: 1px solid var(--border);
            border-radius: 16px; padding: 13px; margin-bottom: 10px;
            display: flex; flex-direction: column; gap: 8px;
        }
        .badge-trial {
            background: #ef4444; color: #fff; font-size: 10px;
            padding: 2px 6px; border-radius: 6px; font-weight: 800;
        }
        .menu-list {
            background: var(--card); border: 1px solid var(--border);
            border-radius: 18px; overflow: hidden; margin-bottom: 14px;
        }
        .menu-row {
            display: flex; justify-content: space-between; align-items: center;
            padding: 14px 16px; border-bottom: 1px solid var(--border); cursor: pointer;
        }
        .menu-row:last-child { border-bottom: none; }
        .plan-card {
            background: var(--card-2); border: 1.5px solid var(--border);
            border-radius: 16px; padding: 14px; display: flex;
            justify-content: space-between; align-items: center;
        }
        .plan-card.best { border-color: #f59e0b; background: rgba(245, 158, 11, 0.08); }
        .plan-badge {
            background: #f59e0b; color: #000; font-size: 10px;
            font-weight: 800; padding: 2px 6px; border-radius: 6px; margin-left: 6px;
        }
        .bottom-nav {
            position: fixed; bottom: 10px; left: 14px; right: 14px;
            background: rgba(24, 24, 28, 0.92); backdrop-filter: blur(16px);
            border: 1px solid rgba(255,255,255,0.12); border-radius: 26px;
            display: flex; padding: 5px; z-index: 100;
        }
        .nav-item {
            flex: 1; background: none; border: none; color: var(--hint);
            border-radius: 20px; padding: 7px 4px; font-size: 11px; font-weight: 600;
            display: flex; flex-direction: column; align-items: center; gap: 2px; cursor: pointer;
        }
        .nav-item.active { background: #27272e; color: #ffffff; }
        .screen { display: none; }
        .screen.active { display: block; }
    </style>
</head>
<body>
    <div id="splash">
        <div class="splash-logo">
            <div style="font-size: 36px;">📅</div>
            <div style="font-weight: 900; font-size: 16px; margin-top: 4px; letter-spacing: -0.5px;">AntiSub</div>
        </div>
        <div class="splash-bar"><div class="splash-fill"></div></div>
        <div style="font-size: 10px; color: var(--hint); letter-spacing: 2px; margin-top: 10px;">ЗАГРУЗКА</div>
    </div>

    <div class="top-bar">
        <div class="brand-title"><span>✺</span><span id="pageTitle">подписки</span></div>
        <div class="currency-toggle">
            <button class="cur-btn" id="cur-USD" onclick="setCurrency('USD')">$</button>
            <button class="cur-btn active" id="cur-RUB" onclick="setCurrency('RUB')">₽</button>
        </div>
    </div>
    <div id="screen-subs" class="screen active">
        <div class="hero-banner" id="heroBanner">
            <div class="hero-overlay"></div>
            <div class="hero-top">
                <button class="glass-btn" onclick="changeBanner()">🖼 Сменить баннер</button>
                <button class="glass-btn" onclick="shareStats()">📤</button>
            </div>
            <div class="hero-bottom">
                <div style="font-size: 12px; color: rgba(255,255,255,0.8);">Расходы в месяц</div>
                <div style="display: flex; align-items: baseline; gap: 8px;">
                    <div class="hero-amount" id="totalMonth">0 ₽</div>
                    <span onclick="document.getElementById('name').focus()" style="font-size: 22px; color: rgba(255,255,255,0.7); cursor: pointer;">+</span>
                </div>
                <div class="hero-sub" id="totalYear">В год: 0 ₽</div>
            </div>
        </div>

        <div class="bento-grid">
            <div class="bento-card" onclick="openScreen('payments', 'платежи')">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(59,130,246,0.18);">📅</div>
                </div>
                <div>
                    <div class="bento-title">Ближайшее списание</div>
                    <div class="bento-val" id="nextBillText">—</div>
                    <div class="bento-desc" id="nextBillSub">Нет платежей</div>
                </div>
            </div>

            <div class="bento-card" onclick="openScreen('payments', 'платежи')">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(245,158,11,0.18);">⏳</div>
                </div>
                <div>
                    <div class="bento-title">До конца месяца</div>
                    <div class="bento-val" id="restMonthText">0 ₽</div>
                    <div class="bento-desc">Предстоящие платежи</div>
                </div>
            </div>

            <div class="bento-card" onclick="document.getElementById('subList').scrollIntoView({behavior:'smooth'})">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(168,85,247,0.18);">📚</div>
                </div>
                <div>
                    <div class="bento-title">Активные подписки</div>
                    <div class="bento-val" id="activeCountText">0 шт.</div>
                    <div class="bento-desc" id="limitHintText">Лимит FREE: 3</div>
                </div>
            </div>

            <div class="bento-card" onclick="openScreen('pro', 'AntiSub PRO')">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(245,158,11,0.2);">👑</div>
                    <span class="bento-tag" id="proGridBadge">PRO</span>
                </div>
                <div>
                    <div class="bento-title">AntiSub PRO</div>
                    <div class="bento-val" id="proGridStatus">Открыть</div>
                    <div class="bento-desc">Все возможности</div>
                </div>
            </div>

            <div class="bento-card" onclick="openScreen('analytics', 'анализ')">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(16,185,129,0.18);">📊</div>
                    <span class="bento-tag">PRO</span>
                </div>
                <div>
                    <div class="bento-title">Анализ расходов</div>
                    <div class="bento-val" id="workHoursCard">0 ч.</div>
                    <div class="bento-desc">Цена в рабочем времени</div>
                </div>
            </div>

            <div class="bento-card" onclick="openScreen('family', 'семья')">
                <div class="bento-head">
                    <div class="bento-icon" style="background: rgba(236,72,153,0.18);">👨‍👩‍👧</div>
                    <span class="bento-tag">PRO</span>
                </div>
                <div>
                    <div class="bento-title">Семейный доступ</div>
                    <div class="bento-val" id="familyCountCard">1 чел.</div>
                    <div class="bento-desc">Общий учёт</div>
                </div>
            </div>
        </div>

        <div class="saved-strip">
            <span>↗ Сэкономлено за год</span>
            <span id="savedTotal">0 ₽</span>
        </div>

        <div style="font-size: 15px; font-weight: 700; margin-bottom: 8px;">Быстрый выбор</div>
        <div class="quick-scroll" id="quickChips"></div>

        <div class="card-box">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <span style="font-weight: 700; font-size: 15px;">Новая подписка</span>
                <span id="formCounter" style="font-size: 12px; color: var(--hint);">0 / 3</span>
            </div>
            <input type="text" id="name" placeholder="Например, Яндекс Плюс">
            <div class="row">
                <input type="number" id="price" placeholder="Цена (₽)">
                <div style="width: 100%;">
                    <input type="number" id="day" min="1" max="31" placeholder="День списания">
                    <div style="font-size: 11px; color: var(--hint); margin-top: 3px; padding-left: 4px;">число месяца (1–31)</div>
                </div>
            </div>
            <label style="display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--hint);">
                <input type="checkbox" id="isTrial" style="width: auto;">
                Это пробный период (напомнить жёстче!)
            </label>
            <button class="btn-white" onclick="addSubscription()">+ Добавить подписку</button>
            <button class="btn-dark" onclick="toggleSmsBox()">📋 Вставить из SMS / выписки</button>
            <div id="smsBox" style="display: none; flex-direction: column; gap: 8px;">
                <textarea id="smsText" rows="3" placeholder="Вставьте текст SMS или выписки банка..."></textarea>
                <button class="btn-white" onclick="parseSms()">Найти и добавить</button>
            </div>
        </div>

        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
            <span style="font-weight: 700; font-size: 15px;">Мои активные подписки</span>
            <span id="listBadge" style="font-size: 12px; color: var(--hint);">0</span>
        </div>
        <div id="subList"></div>
    </div>
    <div id="screen-payments" class="screen">
        <div class="bento-grid">
            <div class="bento-card">
                <div class="bento-icon" style="background: rgba(59,130,246,0.18);">📅</div>
                <div>
                    <div class="bento-title">До конца месяца</div>
                    <div class="bento-val" id="payRestMonth">0 ₽</div>
                </div>
            </div>
            <div class="bento-card">
                <div class="bento-icon" style="background: rgba(16,185,129,0.18);">💳</div>
                <div>
                    <div class="bento-title">За год</div>
                    <div class="bento-val" id="payTotalYear">0 ₽</div>
                </div>
            </div>
        </div>

        <div style="display: flex; justify-content: space-between; align-items: center; margin: 14px 0 10px;">
            <span style="font-weight: 700; font-size: 16px;">Ближайшие списания</span>
            <button class="glass-btn" onclick="openScreen('subs', 'подписки')">+ Добавить</button>
        </div>
        <div id="upcomingList"></div>

        <div style="font-weight: 700; font-size: 16px; margin: 18px 0 10px;">Отменённые подписки</div>
        <div id="canceledList" class="card-box" style="text-align: center; color: var(--hint); font-size: 13px;">
            Пока нет отменённых подписок
        </div>
    </div>

    <div id="screen-profile" class="screen">
        <div class="card-box" style="align-items: center; text-align: center; padding: 20px;">
            <div style="width: 68px; height: 68px; border-radius: 50%; background: var(--card-2); border: 2px solid var(--border); display: flex; align-items: center; justify-content: center; font-size: 30px;">📅</div>
            <div style="font-size: 19px; font-weight: 800; margin-top: 4px;" id="profName">Пользователь</div>
            <div style="font-size: 12px; color: var(--hint);">Твой личный трекер подписок</div>
            <span id="profBadge" style="background: var(--card-2); border: 1px solid var(--border); padding: 4px 12px; border-radius: 20px; font-size: 11px; font-weight: 800; margin-top: 4px;">FREE</span>
        </div>

        <div class="bento-grid">
            <div class="bento-card">
                <div class="bento-icon" style="background: rgba(59,130,246,0.18);">💳</div>
                <div>
                    <div class="bento-title">Расходы в месяц</div>
                    <div class="bento-val" id="profMonth">0 ₽</div>
                </div>
            </div>
            <div class="bento-card">
                <div class="bento-icon" style="background: rgba(16,185,129,0.18);">📊</div>
                <div>
                    <div class="bento-title">Экономия за год</div>
                    <div class="bento-val" id="profSaved">0 ₽</div>
                </div>
            </div>
        </div>

        <div class="menu-list">
            <div class="menu-row" onclick="openScreen('analytics', 'анализ')">
                <div><b>📊 Анализ расходов</b><br><span style="font-size: 12px; color: var(--hint);">Статистика и 5 схем экономии</span></div>
                <span style="color: var(--hint);">›</span>
            </div>
            <div class="menu-row" onclick="openScreen('family', 'семья')">
                <div><b>👨‍👩‍👧 Семья</b><br><span style="font-size: 12px; color: var(--hint);">Участники и общие расходы</span></div>
                <span style="color: var(--hint);">›</span>
            </div>
            <div class="menu-row" onclick="openScreen('ref', 'друзья')">
                <div><b>👥 Друзья</b><br><span style="font-size: 12px; color: var(--hint);">Приглашения и рейтинг</span></div>
                <span style="color: var(--hint);">›</span>
            </div>
            <div class="menu-row" onclick="openScreen('pro', 'AntiSub PRO')">
                <div><b>👑 AntiSub PRO</b><br><span style="font-size: 12px; color: var(--hint);">Все возможности</span></div>
                <span style="color: var(--hint);">›</span>
            </div>
            <div class="menu-row" onclick="openScreen('subs', 'подписки'); toggleSmsBox();">
                <div><b>💬 Импорт из SMS</b><br><span style="font-size: 12px; color: var(--hint);">Добавить подписки из выписки</span></div>
                <span style="color: var(--hint);">›</span>
            </div>
        </div>
    </div>

    <div id="screen-analytics" class="screen">
        <div id="hacksLocked" class="card-box" style="text-align: center; padding: 24px;">
            <div style="font-size: 32px;">👑</div>
            <h3 style="margin: 4px 0;">Раздел «Анализ» доступен на PRO</h3>
            <p style="font-size: 13px; color: var(--hint); margin: 0 0 12px;">Доступно на тарифе PRO</p>
            <button class="btn-white" onclick="openScreen('pro', 'AntiSub PRO')">Открыть PRO</button>
        </div>
        <div id="hacksContent" style="display: none;">
            <div class="card-box">
                <h3 style="margin: 0;">⏳ Цена в рабочем времени</h3>
                <p id="workHoursText" style="margin: 0; font-size: 14px; color: var(--hint); line-height: 1.5;"></p>
            </div>
            <div class="card-box">
                <h3 style="margin: 0 0 4px;">💡 5 схем экономии</h3>
                <div style="font-size: 13px; color: var(--hint); line-height: 1.6;">
                    <b>1. Отменяйте триал сразу</b> — доступ сохранится до конца пробного периода.<br>
                    <b>2. Годовая оплата</b> — экономит 15–25% бюджета.<br>
                    <b>3. Семейные тарифы</b> — делите подписку на 3–4 аккаунта.<br>
                    <b>4. Apple ID / Google Play</b> — проверьте скрытые списания в магазине приложений.<br>
                    <b>5. Правило 30 дней</b> — не открывали сервис месяц, смело отключайте.
                </div>
            </div>
        </div>
    </div>
    <div id="screen-family" class="screen">
        <div id="familyLocked" class="card-box" style="text-align: center; padding: 24px;">
            <div style="font-size: 32px;">👑</div>
            <h3 style="margin: 4px 0;">Семейный доступ на PRO</h3>
            <p style="font-size: 13px; color: var(--hint); margin: 0 0 12px;">Доступно на тарифе PRO</p>
            <button class="btn-white" onclick="openScreen('pro', 'AntiSub PRO')">Открыть PRO</button>
        </div>
        <div id="familyContent" style="display: none;">
            <div class="card-box">
                <h3 style="margin: 0;">👨‍👩‍👧 Ваш семейный код</h3>
                <div id="familyCodeDisplay" style="font-size: 22px; font-weight: 800; letter-spacing: 2px; text-align: center; padding: 10px; background: var(--card-2); border-radius: 12px;">—</div>
            </div>
            <div class="card-box">
                <h3 style="margin: 0;">🔗 Подключиться к семье</h3>
                <input type="text" id="joinCodeInput" placeholder="Введите код семьи">
                <button class="btn-white" onclick="joinFamily()">Подключиться</button>
            </div>
        </div>
    </div>

    <div id="screen-ref" class="screen">
        <div class="card-box" style="text-align: center;">
            <h3 style="margin: 0;">👥 Приглашайте друзей</h3>
            <p style="font-size: 13px; color: var(--hint); margin: 0;">Приглашено друзей: <b id="refCountText" style="color: #fff;">0</b></p>
            <p style="font-size: 12px; color: var(--hint); margin: 0;">За каждых 5 друзей дарим +5 дней PRO!</p>
            <button class="btn-white" onclick="inviteFriend()">📨 Поделиться ссылкой</button>
        </div>
        <div class="card-box">
            <h3 style="margin: 0;">🏆 Топ экономии</h3>
            <div id="leaderboardList" style="display: flex; flex-direction: column; gap: 8px; font-size: 14px;"></div>
        </div>
    </div>

    <div id="screen-pro" class="screen">
        <div class="hero-banner" style="min-height: 120px; background: linear-gradient(135deg, #78350f, #451a03);">
            <div class="hero-overlay"></div>
            <div class="hero-bottom">
                <div style="font-size: 11px; font-weight: 800; color: #fbbf24; letter-spacing: 1px;">ПОЛНЫЙ КОНТРОЛЬ</div>
                <div style="font-size: 26px; font-weight: 800;">Без ограничений</div>
                <div style="font-size: 12px; color: rgba(255,255,255,0.8);">Подписки, анализ и семейный доступ</div>
            </div>
        </div>

        <div class="card-box" style="font-size: 13px; line-height: 1.7;">
            <b>Что открывает PRO:</b>
            <div>✓ Безлимит подписок (на FREE — до 3)</div>
            <div>✓ Парсер подписок из SMS и выписки</div>
            <div>✓ Раздел «Анализ» и 5 схем экономии</div>
            <div>✓ Семейный доступ и настройка баннера</div>
        </div>

        <div class="card-box">
            <div style="font-weight: 800; font-size: 16px;">Выбери тариф</div>
            <div class="plan-card">
                <div>
                    <div style="font-weight: 700; font-size: 15px;">1 месяц</div>
                    <div style="font-size: 12px; color: var(--hint);">Доступ ко всем функциям</div>
                </div>
                <button class="btn-white" onclick="buyPro('month')" style="padding: 9px 14px;">249 ₽</button>
            </div>
            <div class="plan-card best">
                <div>
                    <div><b style="font-size: 15px;">1 год</b><span class="plan-badge">ВЫГОДА 33% (1 000 ₽)</span></div>
                    <div style="font-size: 12px; color: var(--hint);">Всего 166 ₽/мес</div>
                </div>
                <button class="btn-white" onclick="buyPro('year')" style="padding: 9px 14px;">2 000 ₽</button>
            </div>
            <div class="plan-card">
                <div>
                    <div style="font-weight: 700; font-size: 15px;">Навсегда</div>
                    <div style="font-size: 12px; color: var(--hint);">Пожизненный доступ</div>
                </div>
                <button class="btn-white" onclick="buyPro('forever')" style="padding: 9px 14px;">4 990 ₽</button>
            </div>
        </div>
    </div>

    <div class="bottom-nav">
        <button class="nav-item active" id="nav-subs" onclick="openScreen('subs', 'подписки')"><span>🔍</span><span>подписки</span></button>
        <button class="nav-item" id="nav-payments" onclick="openScreen('payments', 'платежи')"><span>🕒</span><span>платежи</span></button>
        <button class="nav-item" id="nav-profile" onclick="openScreen('profile', 'профиль')"><span>💳</span><span>профиль</span></button>
    </div>
    <script>
        var botUsername = "__BOT_USERNAME__";
        var userId = 123456789;
        var userName = "Пользователь";
        var currency = "RUB";
        var usdRate = 92;
        var lastData = null;
        var currentYearSum = 0;
        var currentSubCount = 0;
        var hasUnlimitedSubs = false;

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

        var p = new URLSearchParams(window.location.search);
        if (p.get('uid')) userId = parseInt(p.get('uid'));

        setTimeout(function() {
            var sp = document.getElementById('splash');
            if (sp) {
                sp.style.opacity = '0';
                setTimeout(function() { sp.style.display = 'none'; }, 400);
            }
        }, 1150);

        var banners = [
            'linear-gradient(135deg, #2e1065 0%, #1e1b4b 50%, #09090b 100%)',
            'linear-gradient(135deg, #064e3b 0%, #022c22 60%, #09090b 100%)',
            'linear-gradient(135deg, #7c2d12 0%, #431407 60%, #09090b 100%)',
            'linear-gradient(135deg, #1e3a8a 0%, #172554 60%, #09090b 100%)',
            'linear-gradient(135deg, #831843 0%, #500724 60%, #09090b 100%)'
        ];
        var bannerIdx = parseInt(localStorage.getItem('antisub_banner_idx') || '0');
        var customBanner = localStorage.getItem('antisub_banner_url') || '';

        function applyBanner() {
            var el = document.getElementById('heroBanner');
            if (customBanner) {
                el.style.backgroundImage = 'url("' + customBanner + '")';
            } else {
                el.style.backgroundImage = banners[bannerIdx % banners.length];
            }
        }

        function changeBanner() {
            if (!hasUnlimitedSubs) {
                if (confirm('Смена баннера доступна на тарифе PRO. Открыть AntiSub PRO?')) {
                    openScreen('pro', 'AntiSub PRO');
                }
                return;
            }
            var choice = prompt('Введите ссылку (URL) на свою картинку для баннера или оставьте поле пустым, чтобы переключить встроенный градиент:');
            if (choice === null) return;
            if (choice.trim() !== '') {
                customBanner = choice.trim();
                localStorage.setItem('antisub_banner_url', customBanner);
            } else {
                customBanner = '';
                localStorage.removeItem('antisub_banner_url');
                bannerIdx = (bannerIdx + 1) % banners.length;
                localStorage.setItem('antisub_banner_idx', bannerIdx);
            }
            applyBanner();
        }

        function fmtMoney(rub) {
            if (currency === 'USD') {
                var val = Math.round(rub / usdRate);
                return '$' + val.toLocaleString('en-US');
            }
            return Math.round(rub).toLocaleString('ru-RU') + ' ₽';
        }

        function setCurrency(cur) {
            currency = cur;
            document.getElementById('cur-RUB').classList.toggle('active', cur === 'RUB');
            document.getElementById('cur-USD').classList.toggle('active', cur === 'USD');
            if (lastData) renderUI(lastData);
        }

        function openScreen(id, title) {
            var screens = document.querySelectorAll('.screen');
            for (var i = 0; i < screens.length; i++) screens[i].classList.remove('active');
            document.getElementById('screen-' + id).classList.add('active');
            document.getElementById('pageTitle').innerText = title;

            var navs = document.querySelectorAll('.nav-item');
            for (var j = 0; j < navs.length; j++) navs[j].classList.remove('active');
            var activeNav = document.getElementById('nav-' + id);
            if (activeNav) activeNav.classList.add('active');
            else document.getElementById('nav-profile').classList.add('active');
            window.scrollTo(0, 0);
        }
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
                var p = presets[i];
                html += '<button class="chip" onclick="fillPreset(' + i + ')">+ ' + p.name + ' · ' + p.price + ' ₽</button>';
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
                if (confirm('Импорт из SMS доступен только на тарифе PRO. Открыть AntiSub PRO?')) {
                    openScreen('pro', 'AntiSub PRO');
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
            alert('Найдено и добавлено подписок: ' + (data.added || 0));
            document.getElementById('smsText').value = '';
            document.getElementById('smsBox').style.display = 'none';
            loadSubscriptions();
        }

        async function buyPro(plan) {
            try {
                var res = await fetch('/api/buy_pro', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: userId, user_name: userName, plan: plan })
                });
                var data = await res.json();
                if (data.status === 'link_sent') {
                    alert('Ссылка на оплату отправлена вам в чат с ботом! Закройте приложение, чтобы перейти в диалог.');
                    if (window.Telegram && window.Telegram.WebApp) {
                        window.Telegram.WebApp.close();
                    }
                } else {
                    alert('Не удалось отправить ссылку. Попробуйте позже.');
                }
            } catch (err) {
                alert('Ошибка: ' + err.message);
            }
        }

        function getManageUrl(name) {
            var n = name.toLowerCase();
            var h = 'https://';
            if (n.indexOf('яндекс') !== -1 || n.indexOf('плюс') !== -1) return h + 'plus.yandex.ru/my';
            if (n.indexOf('кинопоиск') !== -1) return h + 'www.kinopoisk.ru/myplus/';
            if (n.indexOf('телеграм') !== -1 || n.indexOf('telegram') !== -1) return h + 't.me/PremiumBot';
            if (n.indexOf('вк') !== -1 || n.indexOf('vk') !== -1) return h + 'https://vk.com';
            if (n.indexOf('сбер') !== -1 || n.indexOf('прайм') !== -1) return h + 'https://sberbank.com';
            if (n.indexOf('т-банк') !== -1 || n.indexOf('pro') !== -1) return h + 'www.tbank.ru/pro/';
            if (n.indexOf('озон') !== -1 || n.indexOf('ozon') !== -1) return h + 'www.ozon.ru/my/premium';
            if (n.indexOf('иви') !== -1 || n.indexOf('ivi') !== -1) return h + 'www.ivi.ru/profile/subscriptions';
            if (n.indexOf('окко') !== -1 || n.indexOf('okko') !== -1) return h + 'okko.tv/settings/subscriptions';
            if (n.indexOf('wink') !== -1 || n.indexOf('винк') !== -1) return h + 'wink.ru/profile/subscriptions';
            if (n.indexOf('мтс') !== -1 || n.indexOf('mts') !== -1) return h + 'premium.mts.ru/';
            if (n.indexOf('старт') !== -1 || n.indexOf('start') !== -1) return h + 'start.ru/settings';
            if (n.indexOf('премьер') !== -1 || n.indexOf('premier') !== -1) return h + 'premier.one/me/subscriptions';
            if (n.indexOf('литрес') !== -1 || n.indexOf('litres') !== -1) return h + 'www.litres.ru/pages/my_subscriptions/';
            if (n.indexOf('авито') !== -1 || n.indexOf('avito') !== -1) return h + 'www.avito.ru/profile/pro';
            if (n.indexOf('spotify') !== -1 || n.indexOf('спотифай') !== -1) return h + 'https://spotify.com';
            if (n.indexOf('apple') !== -1 || n.indexOf('icloud') !== -1) return h + 'https://apple.com';
            if (n.indexOf('youtube') !== -1 || n.indexOf('ютуб') !== -1) return h + 'https://google.com';
            return h + 'ya.ru/search/?text=' + encodeURIComponent('как отключить подписку ' + name);
        }

        function manageSubscription(btn) {
            var name = btn.getAttribute('data-name') || '';
            var url = getManageUrl(name);
            var tg = window.Telegram && window.Telegram.WebApp;
            if (tg) {
                if (url.indexOf('t.me/') !== -1) tg.openTelegramLink(url);
                else tg.openLink(url);
            } else {
                window.open(url, '_blank');
            }
        }
        function shareStats() {
            var sumStr = fmtMoney(currentYearSum);
            var txt = 'Я трачу на подписки ' + sumStr + ' в год 😱 А сколько ты?';
            var base = 'https://t.' + 'me/';
            var link = base + botUsername + '?start=ref_' + userId;
            var u = base + 'share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(txt);
            var tg = window.Telegram && window.Telegram.WebApp;
            if (tg) tg.openTelegramLink(u);
            else window.open(u, '_blank');
        }

        function inviteFriend() {
            var txt = 'AntiSub — трекер подписок в Telegram. Напоминает отключить триал до списания!';
            var base = 'https://t.' + 'me/';
            var link = base + botUsername + '?start=ref_' + userId;
            var u = base + 'share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(txt);
            var tg = window.Telegram && window.Telegram.WebApp;
            if (tg) tg.openTelegramLink(u);
            else window.open(u, '_blank');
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
                alert('Вы подключились к семейному списку!');
                loadSubscriptions();
            } else {
                alert('Код не найден.');
            }
        }

        function renderUI(data) {
            lastData = data;
            var list = document.getElementById('subList');
            var upList = document.getElementById('upcomingList');
            list.innerHTML = '';
            upList.innerHTML = '';

            var monthSum = 0;
            var restMonth = 0;
            var today = new Date().getDate();
            var nearestSub = null;
            var minDiff = 99;
            var subs = data.subscriptions || [];

            if (subs.length === 0) {
                var emptyHtml = '<div class="card-box" style="text-align: center; color: var(--hint); font-size: 13px;">Пока нет добавленных подписок<br><span style="font-size: 11px;">Добавь первую, чтобы увидеть расходы</span></div>';
                list.innerHTML = emptyHtml;
                upList.innerHTML = emptyHtml;
            } else {
                for (var i = 0; i < subs.length; i++) {
                    var sub = subs[i];
                    monthSum += sub.price;
                    if (sub.billing_day >= today) restMonth += sub.price;
                    var diff = (sub.billing_day >= today) ? (sub.billing_day - today) : (30 - today + sub.billing_day);
                    if (diff < minDiff) { minDiff = diff; nearestSub = sub; }

                    var badge = sub.is_trial ? ' <span class="badge-trial">ПРОБНЫЙ</span>' : '';
                    var cleanName = sub.name.replace(/"/g, '');
                    var itemHtml = '<div class="sub-item">';
                    itemHtml += '<div style="display: flex; justify-content: space-between; align-items: center;">';
                    itemHtml += '<div><b style="font-size: 15px;">' + sub.name + '</b>' + badge + '<br><span style="font-size: 12px; color: var(--hint);">Списание ' + sub.billing_day + '-го числа</span></div>';
                    itemHtml += '<span style="font-weight: 800; font-size: 15px;">' + fmtMoney(sub.price) + '</span></div>';
                    itemHtml += '<div style="display: flex; justify-content: flex-end; gap: 8px; border-top: 1px solid var(--border); padding-top: 8px;">';
                    itemHtml += '<button data-name="' + cleanName + '" onclick="manageSubscription(this)" class="glass-btn">Управлять ↗</button>';
                    itemHtml += '<button onclick="deleteSubscription(' + sub.id + ', ' + sub.price + ', \'' + cleanName + '\')" style="background: rgba(239,68,68,0.15); color: #ef4444; border: none; border-radius: 10px; padding: 6px 10px; font-weight: 700; cursor: pointer;">✕</button>';
                    itemHtml += '</div></div>';
                    list.innerHTML += itemHtml;
                    upList.innerHTML += itemHtml;
                }
            }
            currentYearSum = monthSum * 12;
            document.getElementById('totalMonth').innerText = fmtMoney(monthSum);
            document.getElementById('totalYear').innerText = 'В год: ' + fmtMoney(currentYearSum);
            document.getElementById('savedTotal').innerText = fmtMoney(data.saved_year || 0);
            document.getElementById('restMonthText').innerText = fmtMoney(restMonth);
            document.getElementById('payRestMonth').innerText = fmtMoney(restMonth);
            document.getElementById('payTotalYear').innerText = fmtMoney(currentYearSum);
            document.getElementById('profMonth').innerText = fmtMoney(monthSum);
            document.getElementById('profSaved').innerText = fmtMoney(data.saved_year || 0);
            document.getElementById('profName').innerText = userName;

            if (nearestSub) {
                var when = (minDiff === 0) ? 'Сегодня' : ('Через ' + minDiff + ' дн.');
                document.getElementById('nextBillText').innerText = when;
                document.getElementById('nextBillSub').innerText = nearestSub.name;
            } else {
                document.getElementById('nextBillText').innerText = '—';
                document.getElementById('nextBillSub').innerText = 'Нет платежей';
            }

            var isPro = data.is_pro || false;
            currentSubCount = subs.length;
            hasUnlimitedSubs = isPro;

            document.getElementById('activeCountText').innerText = currentSubCount + ' шт.';
            document.getElementById('listBadge').innerText = currentSubCount;
            document.getElementById('limitHintText').innerText = isPro ? 'Безлимит активен' : 'Лимит FREE: 3';
            document.getElementById('formCounter').innerText = isPro ? (currentSubCount + ' / ∞') : (currentSubCount + ' / 3');

            var hours = Math.round(currentYearSum / 500);
            document.getElementById('workHoursCard').innerText = hours + ' ч.';
            document.getElementById('workHoursText').innerText = 'Ваши подписки стоят ' + fmtMoney(currentYearSum) + ' в год — это ~' + hours + ' часов (или ' + Math.ceil(hours / 8) + ' рабочих дней) вашей работы.';

            document.getElementById('refCountText').innerText = data.referrals || 0;
            document.getElementById('familyCodeDisplay').innerText = data.family_code || '—';
            document.getElementById('familyCountCard').innerText = (data.family_members || 1) + ' чел.';

            if (isPro) {
                var daysText = (data.pro_days_left === -1) ? 'НАВСЕГДА' : (data.pro_days_left + ' дн.');
                document.getElementById('proGridStatus').innerText = daysText;
                document.getElementById('profBadge').innerText = '👑 PRO · ' + daysText;
                document.getElementById('profBadge').style.color = '#fbbf24';
                document.getElementById('hacksLocked').style.display = 'none';
                document.getElementById('hacksContent').style.display = 'block';
                document.getElementById('familyLocked').style.display = 'none';
                document.getElementById('familyContent').style.display = 'block';
            } else {
                document.getElementById('proGridStatus').innerText = 'Открыть';
                document.getElementById('profBadge').innerText = 'FREE';
            }

            var canceled = JSON.parse(localStorage.getItem('antisub_canceled') || '[]');
            var cBox = document.getElementById('canceledList');
            if (canceled.length > 0) {
                var cHtml = '';
                for (var c = 0; c < canceled.length; c++) {
                    cHtml += '<div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid var(--border);"><span>' + canceled[c].name + '</span><span style="color:#34d399;">+' + fmtMoney(canceled[c].price * 12) + '/год</span></div>';
                }
                cBox.innerHTML = cHtml;
                cBox.style.textAlign = 'left';
            }

            var lbHtml = '';
            var leaders = data.leaders || [];
            for (var k = 0; k < leaders.length; k++) {
                lbHtml += '<div style="display:flex; justify-content:space-between;"><span>' + (k + 1) + '. ' + leaders[k].name + '</span><b>' + fmtMoney(leaders[k].saved) + '</b></div>';
            }
            document.getElementById('leaderboardList').innerHTML = lbHtml || '<span style="color: var(--hint);">Пока пусто — стань первым!</span>';
        }

        async function loadSubscriptions() {
            try {
                var url = '/api/subs?user_id=' + userId + '&name=' + encodeURIComponent(userName);
                var res = await fetch(url);
                var data = await res.json();
                renderUI(data);
            } catch (err) {
                console.error(err);
            }
        }
        async function addSubscription() {
            if (!hasUnlimitedSubs && currentSubCount >= 3) {
                if (confirm('На FREE доступно до 3 подписок. Открыть AntiSub PRO для безлимита?')) {
                    openScreen('pro', 'AntiSub PRO');
                }
                return;
            }
            var name = document.getElementById('name').value.trim();
            var price = parseFloat(document.getElementById('price').value);
            var billing_day = parseInt(document.getElementById('day').value);
            var is_trial = document.getElementById('isTrial').checked ? 1 : 0;

            if (!name || isNaN(price) || isNaN(billing_day) || billing_day < 1 || billing_day > 31) {
                alert('Заполните название, цену и число месяца (1–31)');
                return;
            }
            var res = await fetch('/api/subs', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    user_id: userId, name: name, price: price,
                    billing_day: billing_day, is_trial: is_trial
                })
            });
            if (res.ok) {
                document.getElementById('name').value = '';
                document.getElementById('price').value = '';
                document.getElementById('day').value = '';
                document.getElementById('isTrial').checked = false;
                loadSubscriptions();
            }
        }

        async function deleteSubscription(id, price, name) {
            var countAsSaved = confirm('Вы отключили подписку «' + name + '»? Добавить ' + fmtMoney(price * 12) + '/год в копилку экономии?');
            if (countAsSaved) {
                var canceled = JSON.parse(localStorage.getItem('antisub_canceled') || '[]');
                canceled.unshift({ name: name, price: price });
                localStorage.setItem('antisub_canceled', JSON.stringify(canceled.slice(0, 20)));
            }
            var url = '/api/subs/' + id + '?user_id=' + userId + '&saved=' + (countAsSaved ? price : 0);
            await fetch(url, { method: 'DELETE' });
            loadSubscriptions();
        }

        applyBanner();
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
            if r_row and r_row[0] % 5 == 0:
                base_dt = datetime.now()
                if r_row[1] and datetime.fromisoformat(r_row[1]) > base_dt:
                    base_dt = datetime.fromisoformat(r_row[1])
                new_pro = (base_dt + timedelta(days=5)).isoformat()
                await db.execute("UPDATE users SET pro_until = ? WHERE user_id = ?", (new_pro, ref_id))
        await db.commit()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть AntiSub", web_app=WebAppInfo(url=f"{WEBAPP_URL}?uid={user_id}"))]
    ])
    await message.answer(
        "AntiSub — личный трекер подписок. Открой приложение, чтобы управлять расходами.",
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

    await message.answer(
        "👑 **Админ-панель AntiSub**\n\n"
        f"👥 Всего пользователей: **{u_row[0] or 0}**\n"
        f"🤝 По рефералке: **{u_row[1] or 0}**\n"
        f"👑 Активных PRO: **{pro_users}**\n"
        f"💳 Подписок: **{s_row[0] or 0}** (на {(s_row[1] or 0) * 12:,.0f} ₽/год)\n"
        f"💰 Сэкономлено: **{(u_row[2] or 0) * 12:,.0f} ₽/год**\n\n"
        "• `/givepro ID дни` — выдать PRO\n"
        "• `/send Текст` — рассылка всем\n"
        "• `/backup` — скачать базу данных",
        parse_mode="Markdown"
    )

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
            await bot.send_message(target_id, f"👑 Вам активирован статус **AntiSub PRO на {days} дн.**!", parse_mode="Markdown")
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
        [InlineKeyboardButton(text="Открыть AntiSub", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users")
        users = await cur.fetchall()
    sent = 0
    for (uid,) in users:
        try:
            await bot.send_message(uid, text, reply_markup=kb)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await message.answer(f"📢 Рассылка завершена. Доставлено: {sent}")

@dp.message(lambda m: m.text == "/backup" and m.from_user.id == ADMIN_ID)
async def admin_backup(message: types.Message):
    if os.path.exists(DB_PATH):
        await message.answer_document(FSInputFile(DB_PATH), caption="💾 Резервная копия базы данных AntiSub")
    else:
        await message.answer("Файл базы данных пока не создан.")

async def buy_pro_api(request):
    data = await request.json()
    user_id = int(data["user_id"])
    user_name = data.get("user_name", "Пользователь")
    plan = data.get("plan", "month")

    plans = {
        "month": ("1 месяц — 249 ₽", 30, "Здравствуйте, я хочу купить подписку PRO на месяц в вашем боте AntiSub за 249 руб"),
        "year": ("1 год — 2 000 ₽", 365, "Здравствуйте, я хочу купить подписку PRO на год в вашем боте AntiSub за 2 000 руб"),
        "forever": ("Навсегда — 4 990 ₽", 36500, "Здравствуйте, я хочу купить подписку PRO навсегда в вашем боте AntiSub за 4 990 руб")
    }
    label, days, prefill_text = plans.get(plan, plans["month"])
    dm_url = "https://t." + "me/" + "sm1let_kotost" + "?text=" + quote(prefill_text)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Написать @sm1let_kotost", url=dm_url)]
    ])
    try:
        await bot.send_message(
            user_id,
            f"👑 **Оформление AntiSub PRO ({label})**\n\n"
            "Нажмите кнопку ниже — откроется личный чат с администратором с уже готовым сообщением для оплаты:",
            parse_mode="Markdown",
            reply_markup=kb
        )
        await bot.send_message(
            ADMIN_ID,
            f"🔔 Пользователь {user_name} (`{user_id}`) нажал оплату тарифа **{label}**.\n"
            f"Выдать после оплаты:\n`/givepro {user_id} {days}`",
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

            f_cur = await db.execute("SELECT COUNT(*) FROM users WHERE family_group = ?", (group,))
            family_members = (await f_cur.fetchone())[0] or 1

            l_cur = await db.execute(
                "SELECT first_name, saved_month FROM users WHERE saved_month > 0 ORDER BY saved_month DESC LIMIT 10"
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
                "family_members": family_members,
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
                    "INSERT INTO subscriptions (user_id, name, price, billing_day, is_trial) VALUES (?, ?, ?, ?, 0)",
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
