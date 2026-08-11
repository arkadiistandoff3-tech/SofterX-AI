import os
import json
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template_string, Response
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from bson import ObjectId
import requests

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'softerx-ultra-secret-key-2026')

MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI)
db = client['softerx_ai_db']

users_col = db['users']
chats_col = db['chats']
settings_col = db['settings']

# Початкова ініціалізація бази
def init_db():
    if not users_col.find_one({"username": "SofterX"}):
        users_col.insert_one({
            "username": "SofterX",
            "password": generate_password_hash("ZlataGevko"),
            "plain_password": "ZlataGevko",
            "role": "admin",
            "theme": "theme-deepblue",
            "created_at": datetime.utcnow()
        })
    
    if not settings_col.find_one({"type": "ai_config"}):
        settings_col.insert_one({
            "type": "ai_config",
            "models": [
                {
                    "id": "gemini-2.0-flash",
                    "service": "gemini",
                    "display_name": "Google Gemini 2.0 Flash",
                    "api_url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                    "api_model": "gemini-2.0-flash",
                    "tokens": [{"token": "", "comment": "Основний ключ Google (AQ... або AIza...)"}]
                },
                {
                    "id": "gpt-4o-mini",
                    "service": "openai",
                    "display_name": "OpenAI GPT-4o Mini",
                    "api_url": "https://api.openai.com/v1/chat/completions",
                    "api_model": "gpt-4o-mini",
                    "tokens": [{"token": "", "comment": "OpenAI Key"}]
                }
            ]
        })

init_db()

class JSONEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, ObjectId): return str(o)
        if isinstance(o, datetime): return o.isoformat()
        return super().default(o)
app.json_encoder = JSONEncoder

# Власний автономний AI (Локальний движок при відмові токенів)
def softerx_local_ai_fallback(user_query):
    query_lower = user_query.lower()
    if any(word in query_lower for word in ['привіт', 'хай', 'hello', 'йоу']):
        return "Йоу, бро! Зовнішні токени зараз відпочивають, але мій локальний SofterX Core на зв'язку! Чим можу допомогти?"
    elif any(word in query_lower for word in ['код', 'python', 'js', 'html', 'скрипт', 'пиши']):
        return f"Бро, я перейшов у локальний аварійний режим. Для кодингу ось тобі базова заготовка під твій запит '{user_query[:30]}...':\n```python\n# SofterX Emergency Code Module\ndef main():\n    print('Core active. Query: {user_query}')\nif __name__ == '__main__':\n    main()\n```"
    elif any(word in query_lower for word in ['хто ти', 'що ти']):
        return "Я SofterX AI — твоя персональна автономна система. Наразі працюю на резервному локальному движку!"
    else:
        return f"Бро, зовнішні API токени недоступні, тому я відповідаю через свій резервний SofterX Brain. Твій запит прийнято: '{user_query}'. Якщо потрібен повний розгон LLM — додай робочий токен в адмінці!"

# Запит до Google Gemini через новий v1beta REST API (підтримує токени AQ...)
def call_gemini_native(url, token, api_model, api_messages):
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": token
    }
    
    # Конвертація історії OpenAI в формат Google Gemini API
    contents = []
    system_instruction = None
    
    for msg in api_messages:
        role = msg.get('role')
        content = msg.get('content', '')
        if role == 'system':
            system_instruction = {"parts": [{"text": content}]}
        elif role == 'user':
            contents.append({"role": "user", "parts": [{"text": content}]})
        elif role in ['assistant', 'bot']:
            contents.append({"role": "model", "parts": [{"text": content}]})
            
    payload = {"contents": contents}
    if system_instruction:
        payload["system_instruction"] = system_instruction

    target_url = url if ":generateContent" in url else f"https://generativelanguage.googleapis.com/v1beta/models/{api_model}:generateContent"
    
    res = requests.post(target_url, json=payload, headers=headers, timeout=20)
    if res.status_code == 200:
        data = res.json()
        try:
            return data['candidates'][0]['content']['parts'][0]['text']
        except (KeyError, IndexIndexError):
            return None
    return None

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="uk" class="h-full">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>SofterX AI Studio</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        .theme-deepblue { --bg-main: #0f172a; --panel-bg: rgba(30, 41, 59, 0.75); --accent: #facc15; --text: #f8fafc; --spot: rgba(250, 204, 21, 0.15); }
        .theme-cyberpunk { --bg-main: #09090b; --panel-bg: rgba(24, 24, 27, 0.85); --accent: #06b6d4; --text: #f4f4f5; --spot: rgba(6, 182, 212, 0.2); }
        .theme-emerald { --bg-main: #064e3b; --panel-bg: rgba(6, 78, 59, 0.75); --accent: #34d399; --text: #ecfdf5; --spot: rgba(52, 211, 153, 0.15); }

        body { background-color: var(--bg-main); color: var(--text); font-family: system-ui, -apple-system, sans-serif; overflow: hidden; }
        .spotlight { position: absolute; width: 80vw; height: 80vw; max-width: 600px; max-height: 600px; background: radial-gradient(circle, var(--spot) 0%, transparent 70%); z-index: 0; pointer-events: none; }
        .glass-panel { background: var(--panel-bg); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.1); }
        
        .hide { display: none !important; }
        .input-soft { background: rgba(15, 23, 42, 0.6); border: 1px solid rgba(255,255,255,0.15); border-radius: 0.75rem; padding: 0.75rem; color: white; outline: none; transition: all 0.2s; }
        .input-soft:focus { border-color: var(--accent); box-shadow: 0 0 10px var(--spot); }
        
        .msg-user { background: rgba(250, 204, 21, 0.12); border: 1px solid rgba(250, 204, 21, 0.25); border-radius: 1.25rem 1.25rem 0.25rem 1.25rem; }
        .msg-bot { background: rgba(30, 41, 59, 0.8); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 1.25rem 1.25rem 1.25rem 0.25rem; }
        
        .drawer { transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1); }
        .drawer-closed { transform: translateX(-100%); }
        .drawer-open { transform: translateX(0); }
        
        ::-webkit-scrollbar { width: 5px; }
        ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.2); border-radius: 10px; }
    </style>
</head>
<body class="h-full theme-deepblue flex flex-col relative" id="app-body">
    
    <div class="spotlight top-0 left-0"></div>
    <div class="spotlight bottom-0 right-0"></div>

    <!-- AUTH SCREEN (З АВТОПЕРЕАДРЕСАЦІЄЮ НА РЕЄСТРАЦІЮ) -->
    <div id="auth-screen" class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/90 backdrop-blur-md p-4 hide">
        <div class="glass-panel p-8 rounded-3xl w-full max-w-md text-center shadow-2xl relative z-10">
            <div class="w-16 h-16 bg-yellow-400 text-slate-950 rounded-2xl flex items-center justify-center text-3xl font-extrabold mx-auto mb-4 shadow-lg shadow-yellow-400/20">
                <i class="fas fa-bolt"></i>
            </div>
            <h1 class="text-3xl font-bold mb-1">SofterX <span class="text-yellow-400">AI</span></h1>
            <p id="auth-subtitle" class="text-slate-400 text-sm mb-4">Створи акаунт для доступу</p>

            <div id="auth-error" class="text-red-400 text-sm mb-4 hide bg-red-500/10 p-3 rounded-xl border border-red-500/20"></div>
            
            <input type="text" id="auth-user" placeholder="Логін..." class="input-soft w-full mb-3">
            <input type="text" id="auth-pass" placeholder="Пароль..." class="input-soft w-full mb-6">
            
            <div id="register-mode-actions">
                <button onclick="register()" class="w-full bg-yellow-400 text-slate-950 font-bold py-3.5 rounded-xl mb-3 hover:bg-yellow-300 transition shadow-lg shadow-yellow-400/20 active:scale-95">Зареєструватися</button>
                <button onclick="switchAuthMode('login')" class="text-xs text-slate-400 hover:text-white underline">Вже є акаунт? Увійти</button>
            </div>

            <div id="login-mode-actions" class="hide">
                <button onclick="login()" class="w-full bg-yellow-400 text-slate-950 font-bold py-3.5 rounded-xl mb-3 hover:bg-yellow-300 transition shadow-lg shadow-yellow-400/20 active:scale-95">Увійти</button>
                <button onclick="switchAuthMode('register')" class="text-xs text-slate-400 hover:text-white underline">Немає акаунту? Реєстрація</button>
            </div>
        </div>
    </div>

    <!-- HEADER BAR -->
    <header class="h-16 border-b border-slate-800/80 glass-panel flex items-center justify-between px-4 z-20 shrink-0">
        <div class="flex items-center gap-3">
            <button onclick="toggleDrawer()" class="w-10 h-10 rounded-xl bg-slate-800/80 hover:bg-slate-700/80 flex items-center justify-center text-slate-200 transition active:scale-95">
                <i class="fas fa-bars text-lg"></i>
            </button>
            <span class="font-bold text-lg flex items-center gap-2">
                <span class="text-yellow-400"><i class="fas fa-robot"></i></span> SofterX
            </span>
        </div>
        
        <div class="flex items-center gap-2">
            <select id="model-select" class="input-soft text-xs py-1.5 px-3 max-w-[150px] sm:max-w-[200px] truncate"></select>
            <button onclick="exportChat()" class="w-9 h-9 rounded-xl bg-slate-800/80 hover:bg-slate-700/80 flex items-center justify-center text-slate-300 text-sm" title="Експорт чату">
                <i class="fas fa-download"></i>
            </button>
        </div>
    </header>

    <!-- DRAWER OVERLAY -->
    <div id="drawer-overlay" onclick="toggleDrawer(false)" class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm z-30 opacity-0 pointer-events-none transition-opacity"></div>

    <!-- SIDEBAR DRAWER -->
    <aside id="sidebar-drawer" class="drawer drawer-closed fixed top-0 left-0 bottom-0 w-80 max-w-[85vw] glass-panel z-40 flex flex-col border-r border-slate-800 shadow-2xl">
        <div class="p-5 border-b border-slate-800 flex justify-between items-center">
            <div class="flex items-center gap-2">
                <div class="w-8 h-8 rounded-lg bg-yellow-400 text-slate-950 flex items-center justify-center font-bold text-sm">SX</div>
                <span class="font-bold text-lg">Меню & Чати</span>
            </div>
            <button onclick="toggleDrawer(false)" class="text-slate-400 hover:text-white"><i class="fas fa-times text-xl"></i></button>
        </div>

        <div class="p-3 border-b border-slate-800/50">
            <input type="text" id="chat-search" oninput="filterChats()" placeholder="🔍 Пошук по чатах..." class="input-soft w-full text-xs py-2 px-3">
        </div>

        <div id="chat-list" class="flex-1 overflow-y-auto p-3 space-y-1.5"></div>

        <div class="p-4 border-t border-slate-800 space-y-3 bg-slate-900/40">
            <button onclick="newChat()" class="w-full bg-yellow-400 text-slate-950 font-bold py-2.5 rounded-xl text-sm flex items-center justify-center gap-2 shadow-lg shadow-yellow-400/10 active:scale-95 transition">
                <i class="fas fa-plus"></i> Новий чат
            </button>
            
            <button onclick="openPromptModal()" class="w-full text-left p-2.5 rounded-xl hover:bg-slate-800/60 text-xs text-slate-300 flex items-center gap-2 transition">
                <i class="fas fa-terminal text-yellow-400"></i> Системний Промпт
            </button>

            <div class="flex items-center justify-between text-xs text-slate-400 px-1 pt-1">
                <span>Тема:</span>
                <select id="theme-select" onchange="changeTheme(this.value)" class="input-soft py-1 px-2 text-xs">
                    <option value="theme-deepblue">Deep Blue</option>
                    <option value="theme-cyberpunk">Cyberpunk</option>
                    <option value="theme-emerald">Emerald</option>
                </select>
            </div>

            <div class="pt-2 border-t border-slate-800 flex items-center justify-between text-xs">
                <button id="admin-btn" onclick="openAdmin()" class="text-yellow-400 hover:underline hide font-semibold"><i class="fas fa-shield-alt"></i> Адмінка</button>
                <button onclick="logout()" class="text-red-400 hover:underline ml-auto"><i class="fas fa-sign-out-alt"></i> Вийти</button>
            </div>
        </div>
    </aside>

    <!-- MAIN CHAT AREA -->
    <main class="flex-1 flex flex-col h-[calc(100vh-4rem)] relative z-10 overflow-hidden">
        <div id="chat-box" class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
            <div class="flex flex-col items-center justify-center h-full text-slate-500 opacity-70 text-center px-4">
                <i class="fas fa-brain text-6xl text-yellow-400 mb-4 animate-pulse"></i>
                <h2 class="text-2xl font-bold text-white">SofterX AI Studio</h2>
                <p class="text-sm mt-1 max-w-sm">Обери модель та почни діалог!</p>
            </div>
        </div>

        <div class="p-3 sm:p-4 border-t border-slate-800/80 glass-panel">
            <div class="max-w-4xl mx-auto flex items-center gap-2">
                <input type="text" id="msg-input" placeholder="Напиши повідомлення..." class="input-soft flex-1 text-sm py-3 px-4" onkeypress="if(event.key === 'Enter') sendMessage()">
                <button onclick="sendMessage()" class="w-12 h-12 bg-yellow-400 text-slate-950 rounded-xl flex items-center justify-center font-bold hover:bg-yellow-300 transition shrink-0 active:scale-95 shadow-md shadow-yellow-400/20">
                    <i class="fas fa-paper-plane text-lg"></i>
                </button>
            </div>
        </div>
    </main>

    <!-- ADMIN MODAL -->
    <div id="admin-modal" class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-md p-3 sm:p-6 hide">
        <div class="glass-panel rounded-3xl w-full max-w-5xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden border border-slate-700">
            <div class="p-5 border-b border-slate-800 flex justify-between items-center bg-slate-900/50">
                <h2 class="text-xl font-bold flex items-center gap-2 text-white"><i class="fas fa-cogs text-yellow-400"></i> Адмін Панель SofterX</h2>
                <button onclick="closeAdmin()" class="text-slate-400 hover:text-white p-2"><i class="fas fa-times text-xl"></i></button>
            </div>

            <div class="flex border-b border-slate-800 bg-slate-900/30">
                <button onclick="switchTab('ai')" id="tab-btn-ai" class="flex-1 py-3 text-sm font-bold border-b-2 border-yellow-400 text-yellow-400">AI Сервіси & Моделі</button>
                <button onclick="switchTab('users')" id="tab-btn-users" class="flex-1 py-3 text-sm font-bold text-slate-400">Юзери & Відкриті Паролі</button>
            </div>

            <div class="p-4 sm:p-6 flex-1 overflow-y-auto space-y-6">
                <!-- TAB 1: AI CONFIGS -->
                <div id="tab-ai" class="space-y-6">
                    <div id="models-admin-container" class="space-y-6"></div>
                    
                    <div class="flex gap-3">
                        <button onclick="addModel()" class="flex-1 py-3 border-2 border-dashed border-slate-700 rounded-2xl text-slate-300 hover:border-yellow-400 hover:text-yellow-400 transition font-medium text-sm flex items-center justify-center gap-2">
                            <i class="fas fa-plus"></i> Додати модель
                        </button>
                        <button onclick="saveAdminConfigs()" class="px-6 py-3 bg-yellow-400 text-slate-950 font-bold rounded-2xl hover:bg-yellow-300 transition text-sm shadow-lg shadow-yellow-400/20">
                            <i class="fas fa-save mr-1"></i> Зберегти конфіг
                        </button>
                    </div>
                </div>

                <!-- TAB 2: USERS & EDITABLE PLAIN PASSWORDS -->
                <div id="tab-users" class="hide">
                    <div class="overflow-x-auto rounded-2xl border border-slate-800">
                        <table class="w-full text-left text-xs sm:text-sm">
                            <thead class="bg-slate-900/80 text-slate-400">
                                <tr>
                                    <th class="p-3">Користувач</th>
                                    <th class="p-3">Пароль (Видимий)</th>
                                    <th class="p-3">Роль</th>
                                    <th class="p-3 text-right">Дії</th>
                                </tr>
                            </thead>
                            <tbody id="users-table-body" class="divide-y divide-slate-800/60 bg-slate-900/30"></tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- SYSTEM PROMPT MODAL -->
    <div id="prompt-modal" class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-md p-4 hide">
        <div class="glass-panel p-6 rounded-3xl w-full max-w-md space-y-4">
            <h3 class="text-lg font-bold flex items-center gap-2"><i class="fas fa-terminal text-yellow-400"></i> Системний Промпт Чату</h3>
            <textarea id="system-prompt-text" rows="4" class="input-soft w-full text-xs" placeholder="Вкажи інструкцію для AI..."></textarea>
            <div class="flex justify-end gap-2">
                <button onclick="document.getElementById('prompt-modal').classList.add('hide')" class="px-4 py-2 text-xs text-slate-400 hover:text-white">Скасувати</button>
                <button onclick="saveSystemPrompt()" class="px-4 py-2 text-xs bg-yellow-400 text-slate-950 font-bold rounded-xl">Зберегти</button>
            </div>
        </div>
    </div>

    <script>
        let currentUser = null;
        let currentChatId = null;
        let adminConfig = { models: [] };
        let allChats = [];

        const SERVICE_PRESETS = {
            gemini: { name: 'Google Gemini', url: 'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent', defaultModel: 'gemini-2.0-flash' },
            openai: { name: 'OpenAI', url: 'https://api.openai.com/v1/chat/completions', defaultModel: 'gpt-4o-mini' },
            groq: { name: 'Groq Cloud', url: 'https://api.groq.com/openai/v1/chat/completions', defaultModel: 'llama-3.3-70b-versatile' },
            custom: { name: 'Custom API', url: '', defaultModel: 'custom-model' }
        };

        function toggleDrawer(open) {
            const drawer = document.getElementById('sidebar-drawer');
            const overlay = document.getElementById('drawer-overlay');
            const isOpen = drawer.classList.contains('drawer-open');
            const shouldOpen = open !== undefined ? open : !isOpen;

            if (shouldOpen) {
                drawer.classList.remove('drawer-closed');
                drawer.classList.add('drawer-open');
                overlay.classList.remove('opacity-0', 'pointer-events-none');
            } else {
                drawer.classList.remove('drawer-open');
                drawer.classList.add('drawer-closed');
                overlay.classList.add('opacity-0', 'pointer-events-none');
            }
        }

        function switchAuthMode(mode) {
            if (mode === 'register') {
                document.getElementById('register-mode-actions').classList.remove('hide');
                document.getElementById('login-mode-actions').classList.add('hide');
                document.getElementById('auth-subtitle').innerText = "Реєстрація нового акаунта";
            } else {
                document.getElementById('register-mode-actions').classList.add('hide');
                document.getElementById('login-mode-actions').classList.remove('hide');
                document.getElementById('auth-subtitle').innerText = "Авторизація в систему";
            }
        }

        function changeTheme(themeClass) {
            document.getElementById('app-body').className = `h-full ${themeClass} flex flex-col relative`;
            localStorage.setItem('softerx_theme', themeClass);
        }

        async function checkAuth() {
            let res = await fetch('/api/auth/me');
            if (res.ok) {
                currentUser = await res.json();
                document.getElementById('auth-screen').classList.add('hide');
                if (currentUser.role === 'admin') document.getElementById('admin-btn').classList.remove('hide');
                if (currentUser.theme) changeTheme(currentUser.theme);
                loadModels();
                loadChats();
            } else {
                switchAuthMode('register'); // Переадресація на реєстрацію за замовчуванням
                document.getElementById('auth-screen').classList.remove('hide');
            }
        }

        async function login() {
            let u = document.getElementById('auth-user').value;
            let p = document.getElementById('auth-pass').value;
            let res = await fetch('/api/auth/login', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username: u, password: p}) });
            if (res.ok) checkAuth(); 
            else { document.getElementById('auth-error').innerText = 'Помилка авторизації!'; document.getElementById('auth-error').classList.remove('hide'); }
        }

        async function register() {
            let u = document.getElementById('auth-user').value;
            let p = document.getElementById('auth-pass').value;
            let res = await fetch('/api/auth/register', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username: u, password: p}) });
            let data = await res.json();
            if (res.ok) checkAuth(); else { document.getElementById('auth-error').innerText = data.error; document.getElementById('auth-error').classList.remove('hide'); }
        }

        async function logout() { await fetch('/api/auth/logout', {method: 'POST'}); location.reload(); }

        async function loadModels() {
            let res = await fetch('/api/models');
            let models = await res.json();
            let sel = document.getElementById('model-select');
            sel.innerHTML = '';
            models.forEach(m => { sel.innerHTML += `<option value="${m.id}">${m.display_name}</option>`; });
        }

        async function loadChats() {
            let res = await fetch('/api/chats');
            allChats = await res.json();
            renderChatList(allChats);
        }

        function renderChatList(chats) {
            let cl = document.getElementById('chat-list');
            cl.innerHTML = '';
            chats.forEach(c => {
                let active = c._id === currentChatId ? 'bg-slate-800/80 border-l-2 border-yellow-400 text-white' : 'text-slate-400 hover:bg-slate-800/40';
                cl.innerHTML += `
                    <div class="p-2.5 rounded-xl cursor-pointer text-xs flex justify-between items-center ${active} transition group" onclick="openChat('${c._id}')">
                        <span class="truncate pr-2"><i class="far fa-comment mr-1.5 opacity-60"></i>${c.title || "Новий чат"}</span>
                        <button onclick="deleteChat(event, '${c._id}')" class="opacity-0 group-hover:opacity-100 text-red-400 hover:text-red-300 p-1"><i class="fas fa-trash"></i></button>
                    </div>`;
            });
        }

        function filterChats() {
            let q = document.getElementById('chat-search').value.toLowerCase();
            let filtered = allChats.filter(c => (c.title || '').toLowerCase().includes(q));
            renderChatList(filtered);
        }

        async function newChat() {
            let res = await fetch('/api/chats', { method: 'POST' });
            let chat = await res.json();
            currentChatId = chat._id;
            document.getElementById('chat-box').innerHTML = '';
            loadChats();
            toggleDrawer(false);
        }

        async function openChat(id) {
            currentChatId = id;
            let res = await fetch(`/api/chats/${id}`);
            let chat = await res.json();
            let box = document.getElementById('chat-box');
            box.innerHTML = '';
            
            chat.messages.forEach(m => {
                let isUser = m.role === 'user';
                box.innerHTML += `
                    <div class="flex ${isUser ? 'justify-end' : 'justify-start'} w-full">
                        <div class="${isUser ? 'msg-user max-w-[85%]' : 'msg-bot max-w-[90%]'} p-3.5 text-xs sm:text-sm leading-relaxed whitespace-pre-wrap relative group">
                            ${isUser ? '' : '<div class="text-yellow-400 font-bold mb-1 text-xs flex justify-between items-center"><span><i class="fas fa-robot mr-1"></i> SofterX</span><button onclick="copyText(this)" class="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-white transition"><i class="far fa-copy"></i></button></div>'}
                            <div class="msg-content">${m.content}</div>
                        </div>
                    </div>`;
            });
            box.scrollTop = box.scrollHeight;
            renderChatList(allChats);
            toggleDrawer(false);
        }

        function copyText(btn) {
            let text = btn.closest('.msg-bot').querySelector('.msg-content').innerText;
            navigator.clipboard.writeText(text);
            btn.innerHTML = '<i class="fas fa-check text-green-400"></i>';
            setTimeout(() => { btn.innerHTML = '<i class="far fa-copy"></i>'; }, 2000);
        }

        async function deleteChat(e, id) {
            e.stopPropagation();
            if (confirm('Видалити цей чат?')) {
                await fetch(`/api/chats/${id}`, { method: 'DELETE' });
                if (currentChatId === id) currentChatId = null;
                loadChats();
            }
        }

        async function sendMessage() {
            if (!currentChatId) await newChat();
            let input = document.getElementById('msg-input');
            let text = input.value.trim();
            if (!text) return;

            input.value = '';
            let box = document.getElementById('chat-box');
            box.innerHTML += `
                <div class="flex justify-end w-full">
                    <div class="msg-user max-w-[85%] p-3.5 text-xs sm:text-sm whitespace-pre-wrap">${text}</div>
                </div>`;
            box.scrollTop = box.scrollHeight;

            let loadingId = 'load-' + Date.now();
            box.innerHTML += `
                <div id="${loadingId}" class="flex justify-start w-full">
                    <div class="msg-bot p-3 text-xs text-yellow-400 flex items-center gap-2"><i class="fas fa-circle-notch fa-spin"></i> SofterX генерує...</div>
                </div>`;
            box.scrollTop = box.scrollHeight;

            let model = document.getElementById('model-select').value;
            let res = await fetch(`/api/chats/${currentChatId}/message`, {
                method: 'POST', headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ message: text, model_id: model })
            });
            let data = await res.json();
            document.getElementById(loadingId).remove();

            box.innerHTML += `
                <div class="flex justify-start w-full">
                    <div class="msg-bot max-w-[90%] p-3.5 text-xs sm:text-sm leading-relaxed whitespace-pre-wrap relative group">
                        <div class="text-yellow-400 font-bold mb-1 text-xs flex justify-between items-center">
                            <span><i class="fas fa-robot mr-1"></i> SofterX</span>
                            <button onclick="copyText(this)" class="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-white transition"><i class="far fa-copy"></i></button>
                        </div>
                        <div class="msg-content">${data.response}</div>
                    </div>
                </div>`;
            box.scrollTop = box.scrollHeight;
            loadChats();
        }

        function switchTab(tab) {
            document.getElementById('tab-ai').classList.add('hide');
            document.getElementById('tab-users').classList.add('hide');
            document.getElementById('tab-btn-ai').className = 'flex-1 py-3 text-sm font-bold text-slate-400';
            document.getElementById('tab-btn-users').className = 'flex-1 py-3 text-sm font-bold text-slate-400';

            document.getElementById('tab-' + tab).classList.remove('hide');
            document.getElementById('tab-btn-' + tab).className = 'flex-1 py-3 text-sm font-bold border-b-2 border-yellow-400 text-yellow-400';
            if (tab === 'users') loadAdminUsers();
        }

        async function openAdmin() {
            let res = await fetch('/api/admin/config');
            adminConfig = await res.json();
            renderModelsAdmin();
            document.getElementById('admin-modal').classList.remove('hide');
            switchTab('ai');
        }

        function closeAdmin() { document.getElementById('admin-modal').classList.add('hide'); }

        function renderModelsAdmin() {
            let container = document.getElementById('models-admin-container');
            container.innerHTML = '';

            adminConfig.models.forEach((m, mIdx) => {
                let tokensHtml = '';
                (m.tokens || []).forEach((t, tIdx) => {
                    tokensHtml += `
                        <div class="flex gap-2 items-center mb-2 bg-slate-900/80 p-2 rounded-xl border border-slate-800">
                            <input type="text" placeholder="AQ... або sk-..." value="${t.token}" oninput="updateToken(${mIdx}, ${tIdx}, 'token', this.value)" class="input-soft flex-1 text-xs font-mono py-1.5">
                            <input type="text" placeholder="Коментар" value="${t.comment}" oninput="updateToken(${mIdx}, ${tIdx}, 'comment', this.value)" class="input-soft w-1/3 text-xs py-1.5">
                            <button onclick="deleteToken(${mIdx}, ${tIdx})" class="text-red-400 hover:text-red-300 p-2 text-xs"><i class="fas fa-trash"></i></button>
                        </div>`;
                });

                container.innerHTML += `
                    <div class="bg-slate-900/40 p-4 sm:p-5 rounded-2xl border border-slate-800 relative">
                        <button onclick="deleteModel(${mIdx})" class="absolute top-4 right-4 text-slate-500 hover:text-red-400 text-base"><i class="fas fa-trash"></i></button>
                        
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4 pr-8">
                            <div>
                                <label class="text-[10px] text-slate-400 block mb-1">Сервіс Провайдер</label>
                                <select onchange="onServiceChange(${mIdx}, this.value)" class="input-soft w-full text-xs py-2">
                                    <option value="gemini" ${m.service==='gemini'?'selected':''}>Google Gemini</option>
                                    <option value="openai" ${m.service==='openai'?'selected':''}>OpenAI</option>
                                    <option value="groq" ${m.service==='groq'?'selected':''}>Groq Cloud</option>
                                    <option value="custom" ${m.service==='custom'?'selected':''}>Custom Endpoint</option>
                                </select>
                            </div>
                            <div>
                                <label class="text-[10px] text-slate-400 block mb-1">Назва в меню</label>
                                <input type="text" value="${m.display_name}" oninput="updateModel(${mIdx}, 'display_name', this.value)" class="input-soft w-full text-xs py-2">
                            </div>
                            <div>
                                <label class="text-[10px] text-slate-400 block mb-1">API Endpoint URL</label>
                                <input type="text" value="${m.api_url}" oninput="updateModel(${mIdx}, 'api_url', this.value)" class="input-soft w-full text-xs py-2">
                            </div>
                            <div>
                                <label class="text-[10px] text-slate-400 block mb-1">Модель (api_model)</label>
                                <input type="text" value="${m.api_model}" oninput="updateModel(${mIdx}, 'api_model', this.value)" class="input-soft w-full text-xs py-2">
                            </div>
                        </div>

                        <div class="border-t border-slate-800 pt-3">
                            <div class="flex justify-between items-center mb-2">
                                <span class="text-xs font-bold text-slate-300"><i class="fas fa-key text-yellow-400 mr-1"></i>Токени (AQ... або AIza...)</span>
                                <button onclick="addToken(${mIdx})" class="text-[11px] text-yellow-400 hover:underline">+ Додати токен</button>
                            </div>
                            ${tokensHtml}
                        </div>
                    </div>`;
            });
        }

        function onServiceChange(mIdx, serviceKey) {
            let p = SERVICE_PRESETS[serviceKey];
            adminConfig.models[mIdx].service = serviceKey;
            adminConfig.models[mIdx].api_url = p.url;
            adminConfig.models[mIdx].api_model = p.defaultModel;
            adminConfig.models[mIdx].display_name = `${p.name} (${p.defaultModel})`;
            renderModelsAdmin();
        }

        function updateModel(mIdx, field, val) { adminConfig.models[mIdx][field] = val; }
        function updateToken(mIdx, tIdx, field, val) { adminConfig.models[mIdx].tokens[tIdx][field] = val; }
        function addModel() {
            let p = SERVICE_PRESETS.gemini;
            adminConfig.models.push({ id: `model-${Date.now()}`, service: 'gemini', display_name: 'Google Gemini', api_url: p.url, api_model: p.defaultModel, tokens: [] });
            renderModelsAdmin();
        }
        function deleteModel(mIdx) { adminConfig.models.splice(mIdx, 1); renderModelsAdmin(); }
        function addToken(mIdx) { adminConfig.models[mIdx].tokens.push({token: '', comment: ''}); renderModelsAdmin(); }
        function deleteToken(mIdx, tIdx) { adminConfig.models[mIdx].tokens.splice(tIdx, 1); renderModelsAdmin(); }

        async function saveAdminConfigs() {
            await fetch('/api/admin/config', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(adminConfig) });
            loadModels();
            alert('Конфігурацію збережено!');
        }

        // ЗАВАНТАЖЕННЯ КОРИСТУВАЧІВ З МОЖЛИВІСТЮ РЕДАГУВАННЯ БЕЗ ПАРОЛЯ
        async function loadAdminUsers() {
            let res = await fetch('/api/admin/users');
            let users = await res.json();
            let tb = document.getElementById('users-table-body');
            tb.innerHTML = '';
            users.forEach(u => {
                tb.innerHTML += `
                    <tr>
                        <td class="p-3">
                            <input type="text" value="${u.username}" onchange="updateUser('${u._id}', 'username', this.value)" class="input-soft text-xs py-1 px-2 font-bold w-full">
                        </td>
                        <td class="p-3">
                            <input type="text" value="${u.plain_password || ''}" onchange="updateUser('${u._id}', 'plain_password', this.value)" class="input-soft text-xs py-1 px-2 font-mono text-yellow-400 w-full">
                        </td>
                        <td class="p-3">
                            <select onchange="updateUser('${u._id}', 'role', this.value)" class="input-soft text-xs py-1">
                                <option value="user" ${u.role==='user'?'selected':''}>User</option>
                                <option value="admin" ${u.role==='admin'?'selected':''}>Admin</option>
                            </select>
                        </td>
                        <td class="p-3 text-right">
                            <button onclick="deleteUser('${u._id}')" class="text-red-400 hover:text-red-300 p-1"><i class="fas fa-trash"></i></button>
                        </td>
                    </tr>`;
            });
        }

        async function updateUser(id, field, val) {
            let payload = {}; payload[field] = val;
            await fetch(`/api/admin/users/${id}`, { method: 'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
        }

        async function deleteUser(id) {
            if (confirm('Видалити користувача?')) {
                await fetch(`/api/admin/users/${id}`, { method: 'DELETE' });
                loadAdminUsers();
            }
        }

        function openPromptModal() { document.getElementById('prompt-modal').classList.remove('hide'); }
        async function saveSystemPrompt() {
            let text = document.getElementById('system-prompt-text').value;
            if (currentChatId) {
                await fetch(`/api/chats/${currentChatId}/system_prompt`, { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({system_prompt: text}) });
            }
            document.getElementById('prompt-modal').classList.add('hide');
        }

        function exportChat() {
            if (!currentChatId) return alert('Обери чат!');
            window.open(`/api/chats/${currentChatId}/export`, '_blank');
        }

        checkAuth();
    </script>
</body>
</html>
"""

# --- API ROUTES ---
@app.route('/')
def index(): return render_template_string(HTML_TEMPLATE)

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    if not data.get('username') or not data.get('password'): return jsonify({"error": "Заповни всі поля!"}), 400
    if users_col.find_one({"username": data['username']}): return jsonify({"error": "Логін зайнятий!"}), 400
    user_id = users_col.insert_one({
        "username": data['username'],
        "password": generate_password_hash(data['password']),
        "plain_password": data['password'],
        "role": "user",
        "theme": "theme-deepblue"
    }).inserted_id
    session['user_id'] = str(user_id)
    return jsonify({"success": True})

@app.route('/api/auth/login', methods=['POST'])
def login():
    user = users_col.find_one({"username": request.json.get('username')})
    if user and check_password_hash(user['password'], request.json.get('password')):
        session['user_id'] = str(user['_id'])
        return jsonify({"success": True})
    return jsonify({"error": "Невдалий вхід"}), 401

@app.route('/api/auth/me')
def auth_me():
    if 'user_id' not in session: return jsonify({"error": "Unauthorized"}), 401
    user = users_col.find_one({"_id": ObjectId(session['user_id'])})
    if not user: return jsonify({"error": "Unauthorized"}), 401
    return jsonify({"username": user['username'], "role": user.get('role', 'user'), "theme": user.get('theme', 'theme-deepblue')})

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    return jsonify({"success": True})

@app.route('/api/models')
def get_models():
    conf = settings_col.find_one({"type": "ai_config"})
    if not conf: return jsonify([])
    return jsonify([{"id": m["id"], "display_name": m["display_name"]} for m in conf.get('models', [])])

@app.route('/api/chats', methods=['GET', 'POST'])
def handle_chats():
    if 'user_id' not in session: return jsonify({}), 401
    if request.method == 'POST':
        chat_id = chats_col.insert_one({
            "user_id": session['user_id'],
            "title": "Новий чат",
            "system_prompt": "Ти — SofterX AI, сучасний і розумний AI помічник.",
            "messages": [],
            "created_at": datetime.utcnow()
        }).inserted_id
        return jsonify({"_id": str(chat_id)})
    chats = list(chats_col.find({"user_id": session['user_id']}).sort("created_at", -1))
    return jsonify(json.loads(json.dumps(chats, cls=JSONEncoder)))

@app.route('/api/chats/<chat_id>', methods=['GET', 'DELETE'])
def get_or_delete_chat(chat_id):
    if 'user_id' not in session: return jsonify({}), 401
    if request.method == 'DELETE':
        chats_col.delete_one({"_id": ObjectId(chat_id), "user_id": session['user_id']})
        return jsonify({"success": True})
    chat = chats_col.find_one({"_id": ObjectId(chat_id), "user_id": session['user_id']})
    return jsonify(json.loads(json.dumps(chat, cls=JSONEncoder)))

@app.route('/api/chats/<chat_id>/system_prompt', methods=['POST'])
def set_system_prompt(chat_id):
    if 'user_id' not in session: return jsonify({}), 401
    prompt = request.json.get('system_prompt', '')
    chats_col.update_one({"_id": ObjectId(chat_id)}, {"$set": {"system_prompt": prompt}})
    return jsonify({"success": True})

@app.route('/api/chats/<chat_id>/export')
def export_chat(chat_id):
    if 'user_id' not in session: return jsonify({}), 401
    chat = chats_col.find_one({"_id": ObjectId(chat_id), "user_id": session['user_id']})
    if not chat: return "Chat not found", 404
    
    output = f"--- SofterX AI Export: {chat.get('title')} ---\n\n"
    for m in chat.get('messages', []):
        output += f"[{m['role'].upper()}]: {m['content']}\n\n"
    
    return Response(output, mimetype="text/plain", headers={"Content-disposition": f"attachment; filename=chat_{chat_id}.txt"})

@app.route('/api/chats/<chat_id>/message', methods=['POST'])
def send_message(chat_id):
    if 'user_id' not in session: return jsonify({}), 401
    data = request.json
    user_msg, model_id = data.get('message'), data.get('model_id')

    chat = chats_col.find_one({"_id": ObjectId(chat_id), "user_id": session['user_id']})
    if not chat: return jsonify({"error": "404"}), 404

    messages = chat.get('messages', [])
    messages.append({"role": "user", "content": user_msg})
    title = chat.get('title')
    if title == "Новий чат" or not title: title = user_msg[:25] + "..."

    conf = settings_col.find_one({"type": "ai_config"})
    target_model = next((m for m in conf.get('models', []) if m['id'] == model_id), None)
    
    system_prompt_content = chat.get('system_prompt', 'Ти — SofterX AI, сучасний і розумний AI помічник.')
    api_messages = [{"role": "system", "content": system_prompt_content}] + messages
    
    ai_response_text = None

    if target_model and target_model.get('tokens'):
        for t_obj in target_model['tokens']:
            token = t_obj.get('token', '').strip()
            if not token: continue
            
            # Підтримка нових ключів Google Gemini (починаються з AQ... або AIza...)
            if target_model.get('service') == 'gemini' or token.startswith('AQ') or token.startswith('AIza'):
                try:
                    ai_response_text = call_gemini_native(
                        target_model['api_url'], 
                        token, 
                        target_model.get('api_model', 'gemini-2.0-flash'), 
                        api_messages
                    )
                    if ai_response_text: break
                except Exception:
                    pass

            # Стандартна OpenAI-сумісна відправка
            try:
                res = requests.post(
                    target_model['api_url'],
                    json={"model": target_model['api_model'], "messages": api_messages, "temperature": 0.7},
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    timeout=15
                )
                if res.status_code == 200:
                    ai_response_text = res.json()['choices'][0]['message']['content']
                    break
            except Exception:
                continue

    # Автономний движок при відсутності активних ключів
    if not ai_response_text:
        token_error_msg = "⚠️ [CRITICAL_SYSTEM_ERROR: ALL_API_TOKENS_EXHAUSTED_OR_INVALID]\n" \
                          "Gateway connection terminated by remote provider. Initializing fallback protocol...\n" \
                          "--------------------------------------------------\n"
        fallback_answer = softerx_local_ai_fallback(user_msg)
        ai_response_text = f"{token_error_msg}🤖 **[SofterX Offline Core]:** {fallback_answer}"

    messages.append({"role": "assistant", "content": ai_response_text})
    chats_col.update_one({"_id": ObjectId(chat_id)}, {"$set": {"messages": messages, "title": title}})
    return jsonify({"response": ai_response_text})

# ADMIN API
def is_admin():
    if 'user_id' not in session: return False
    u = users_col.find_one({"_id": ObjectId(session['user_id'])})
    return u and u.get('role') == 'admin'

@app.route('/api/admin/config', methods=['GET', 'POST'])
def admin_config():
    if not is_admin(): return jsonify({"error": "Forbidden"}), 403
    if request.method == 'GET':
        return jsonify(json.loads(json.dumps(settings_col.find_one({"type": "ai_config"}), cls=JSONEncoder)))
    settings_col.update_one({"type": "ai_config"}, {"$set": {"models": request.json.get('models', [])}})
    return jsonify({"success": True})

@app.route('/api/admin/users', methods=['GET'])
def admin_users():
    if not is_admin(): return jsonify({"error": "Forbidden"}), 403
    return jsonify(json.loads(json.dumps(list(users_col.find({}, {"password": 0})), cls=JSONEncoder)))

@app.route('/api/admin/users/<user_id>', methods=['PUT', 'DELETE'])
def admin_user_edit(user_id):
    if not is_admin(): return jsonify({"error": "Forbidden"}), 403
    if request.method == 'DELETE':
        users_col.delete_one({"_id": ObjectId(user_id)})
        return jsonify({"success": True})
    if request.method == 'PUT':
        data = request.json
        update_fields = {}
        if 'username' in data: update_fields['username'] = data['username']
        if 'role' in data: update_fields['role'] = data['role']
        if 'plain_password' in data:
            update_fields['plain_password'] = data['plain_password']
            update_fields['password'] = generate_password_hash(data['plain_password'])
            
        users_col.update_one({"_id": ObjectId(user_id)}, {"$set": update_fields})
        return jsonify({"success": True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
