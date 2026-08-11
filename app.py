import os
import json
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template_string
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from bson import ObjectId
import requests

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'super-secret-softerx-key-bro')

# Підключення до бази MongoDB
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI)
db = client['softerx_ai_db']

users_col = db['users']
chats_col = db['chats']
settings_col = db['settings']

def init_db():
    if not users_col.find_one({"username": "SofterX"}):
        users_col.insert_one({
            "username": "SofterX",
            "password": generate_password_hash("ZlataGevko"),
            "role": "admin",
            "created_at": datetime.utcnow()
        })
        print("🤖 SofterX admin created!")
    
    if not settings_col.find_one({"type": "ai_config"}):
        settings_col.insert_one({
            "type": "ai_config",
            "models": [
                {
                    "id": "zx-1",
                    "display_name": "ZX-1 (Fast)",
                    "api_url": "https://api.openai.com/v1/chat/completions",
                    "api_model": "gpt-3.5-turbo",
                    "tokens": [{"token": "", "comment": "Дефолтний токен"}] 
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

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="uk" class="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SofterX AI</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <script>
        tailwind.config = {
            darkMode: 'class',
            theme: { 
                extend: { 
                    colors: { 
                        deepblue: '#0f172a', /* Темно-синій фон */
                        panelbg: 'rgba(30, 41, 59, 0.7)', /* Напівпрозорий синій для панелей */
                        primary: '#facc15', /* Жовтий акцент */
                        textlight: '#f8fafc' 
                    }
                }
            }
        }
    </script>
    <style>
        body { 
            background-color: #0f172a; 
            color: #f8fafc; 
            font-family: 'Segoe UI', sans-serif; 
            position: relative;
        }
        /* Жовті м'які плями (Soft Design) */
        .spot-1 { position: absolute; top: -10%; left: -10%; width: 50vw; height: 50vw; background: radial-gradient(circle, rgba(250,204,21,0.15) 0%, rgba(15,23,42,0) 70%); z-index: -1; pointer-events: none; }
        .spot-2 { position: absolute; bottom: -20%; right: -10%; width: 60vw; height: 60vw; background: radial-gradient(circle, rgba(250,204,21,0.1) 0%, rgba(15,23,42,0) 70%); z-index: -1; pointer-events: none; }
        
        .hide { display: none !important; }
        .glass-panel { background: rgba(30, 41, 59, 0.6); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.1); }
        .message-bot { background: rgba(51, 65, 85, 0.8); padding: 1.2rem; border-radius: 1.5rem; border-bottom-left-radius: 0.5rem; margin-bottom: 1rem; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); backdrop-filter: blur(8px); border: 1px solid rgba(255, 255, 255, 0.05); }
        .message-user { background: rgba(250, 204, 21, 0.15); padding: 1.2rem; border-radius: 1.5rem; border-bottom-right-radius: 0.5rem; margin-bottom: 1rem; text-align: right; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); border: 1px solid rgba(250, 204, 21, 0.2); color: #fdf6e3; }
        .scrollbar-hide::-webkit-scrollbar { display: none; }
        .tab-btn.active { border-bottom: 2px solid #facc15; color: #facc15; }
        .input-soft { background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(255,255,255,0.1); border-radius: 0.75rem; padding: 0.75rem; color: white; outline: none; transition: all 0.3s; }
        .input-soft:focus { border-color: #facc15; box-shadow: 0 0 10px rgba(250,204,21,0.2); }
    </style>
</head>
<body class="h-screen flex overflow-hidden">
    <!-- Фонові плями -->
    <div class="spot-1"></div>
    <div class="spot-2"></div>

    <!-- AUTH SCREEN -->
    <div id="auth-screen" class="absolute inset-0 z-50 flex items-center justify-center bg-deepblue/90 backdrop-blur-md hide">
        <div class="glass-panel p-10 rounded-3xl shadow-2xl w-96 text-center">
            <div class="text-primary text-5xl mb-4"><i class="fas fa-fingerprint"></i></div>
            <h1 class="text-3xl font-bold text-white mb-6 tracking-wide">SofterX <span class="text-primary">ID</span></h1>
            <div id="auth-error" class="text-red-400 text-sm mb-4 hide bg-red-900/30 p-2 rounded-lg"></div>
            <input type="text" id="auth-user" placeholder="Логін, бро..." class="input-soft w-full mb-4">
            <input type="password" id="auth-pass" placeholder="Пароль..." class="input-soft w-full mb-6">
            <button onclick="login()" class="w-full bg-primary text-deepblue font-bold py-3 rounded-xl mb-3 hover:shadow-[0_0_15px_rgba(250,204,21,0.5)] transition-all">Увійти</button>
            <button onclick="register()" class="w-full border border-primary text-primary font-bold py-3 rounded-xl hover:bg-primary/10 transition-all">Створити акаунт</button>
        </div>
    </div>

    <!-- SIDEBAR -->
    <div class="w-72 glass-panel h-full flex flex-col z-10 border-r border-slate-700/50">
        <div class="p-6 flex justify-between items-center border-b border-slate-700/50">
            <span class="font-bold text-2xl text-white flex items-center gap-2">
                <div class="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-deepblue text-sm"><i class="fas fa-robot"></i></div>
                SofterX
            </span>
            <button onclick="newChat()" class="text-slate-400 hover:text-primary transition bg-slate-800/50 w-8 h-8 rounded-full flex items-center justify-center"><i class="fas fa-pen"></i></button>
        </div>
        <div id="chat-list" class="flex-1 overflow-y-auto p-4 space-y-2 scrollbar-hide"></div>
        <div class="p-4 border-t border-slate-700/50 space-y-3">
            <div class="text-xs text-slate-400 uppercase tracking-widest mb-1 ml-1">Модель AI</div>
            <select id="model-select" class="input-soft w-full text-sm cursor-pointer"></select>
            <button id="admin-btn" onclick="openAdmin()" class="w-full text-left p-3 rounded-xl hover:bg-slate-700/50 hide text-sm text-slate-300 transition"><i class="fas fa-sliders-h mr-3 text-primary"></i>Налаштування</button>
            <button onclick="logout()" class="w-full text-left p-3 rounded-xl hover:bg-red-900/30 text-sm text-red-400 transition"><i class="fas fa-sign-out-alt mr-3"></i>Вийти</button>
        </div>
    </div>

    <!-- MAIN CHAT -->
    <div class="flex-1 flex flex-col h-full relative z-10">
        <div id="chat-box" class="flex-1 overflow-y-auto p-8 space-y-4 scrollbar-hide">
            <div class="flex flex-col items-center justify-center h-full text-slate-500 opacity-60">
                <i class="fas fa-bolt text-7xl mb-6 text-primary drop-shadow-[0_0_15px_rgba(250,204,21,0.3)]"></i>
                <h2 class="text-3xl font-bold text-white">Йоу! Готовий кодити.</h2>
                <p class="mt-2">Обери чат або напиши щось нове.</p>
            </div>
        </div>
        <div class="p-6">
            <div class="max-w-4xl mx-auto flex items-center glass-panel rounded-2xl p-2 shadow-lg">
                <input type="text" id="msg-input" placeholder="Запитай SofterX..." class="flex-1 bg-transparent p-3 outline-none text-white placeholder-slate-400" onkeypress="if(event.key === 'Enter') sendMessage()">
                <button onclick="sendMessage()" class="bg-primary text-deepblue w-12 h-12 rounded-xl ml-2 hover:shadow-[0_0_10px_rgba(250,204,21,0.5)] transition flex items-center justify-center"><i class="fas fa-paper-plane"></i></button>
            </div>
        </div>
    </div>

    <!-- ADMIN MODAL -->
    <div id="admin-modal" class="absolute inset-0 z-50 flex items-center justify-center bg-deepblue/80 backdrop-blur-sm hide">
        <div class="glass-panel p-8 rounded-3xl w-3/4 max-h-[85vh] overflow-y-auto relative shadow-2xl border border-slate-600/50 scrollbar-hide">
            <h2 class="text-3xl font-bold text-white mb-6 flex items-center gap-3"><i class="fas fa-cogs text-primary"></i> Панель Керування</h2>
            
            <div class="flex border-b border-slate-700 mb-6 space-x-6">
                <button onclick="switchTab('ai')" id="tab-btn-ai" class="tab-btn active pb-3 text-lg font-medium transition">AI Моделі</button>
                <button onclick="switchTab('users')" id="tab-btn-users" class="tab-btn pb-3 text-slate-400 text-lg font-medium transition">Користувачі</button>
            </div>

            <!-- TAB 1: AI Configs -->
            <div id="tab-ai" class="space-y-6">
                <div id="models-admin-container" class="space-y-6"></div>
                <button onclick="addModel()" class="w-full py-4 border-2 border-dashed border-slate-600 rounded-2xl text-slate-400 hover:text-primary hover:border-primary hover:bg-primary/5 transition flex items-center justify-center gap-2">
                    <i class="fas fa-plus-circle"></i> Додати нову модель
                </button>
                <div class="mt-8 flex justify-end">
                    <button onclick="saveAdminConfigs()" class="px-8 py-3 bg-primary text-deepblue rounded-xl font-bold text-lg hover:shadow-[0_0_15px_rgba(250,204,21,0.4)] transition">Зберегти всі зміни</button>
                </div>
            </div>

            <!-- TAB 2: Users -->
            <div id="tab-users" class="hide space-y-4">
                <div class="glass-panel rounded-2xl overflow-hidden">
                    <table class="w-full text-left text-sm border-collapse">
                        <thead class="bg-slate-800/50">
                            <tr>
                                <th class="p-4 font-semibold text-slate-300">ID</th>
                                <th class="p-4 font-semibold text-slate-300">Username</th>
                                <th class="p-4 font-semibold text-slate-300">Роль</th>
                                <th class="p-4 font-semibold text-slate-300">Дії</th>
                            </tr>
                        </thead>
                        <tbody id="users-table-body" class="divide-y divide-slate-700/50"></tbody>
                    </table>
                </div>
            </div>

            <button onclick="document.getElementById('admin-modal').classList.add('hide')" class="absolute top-6 right-6 text-slate-400 hover:text-white bg-slate-800 p-2 rounded-full w-10 h-10 flex items-center justify-center transition"><i class="fas fa-times"></i></button>
        </div>
    </div>

    <script>
        let currentChatId = null;
        let currentUser = null;
        let adminConfig = { models: [] };

        async function checkAuth() {
            let res = await fetch('/api/auth/me');
            if (res.ok) {
                currentUser = await res.json();
                document.getElementById('auth-screen').classList.add('hide');
                if (currentUser.role === 'admin') document.getElementById('admin-btn').classList.remove('hide');
                loadModels();
                loadChats();
            } else {
                document.getElementById('auth-screen').classList.remove('hide');
            }
        }

        async function login() {
            let u = document.getElementById('auth-user').value;
            let p = document.getElementById('auth-pass').value;
            let res = await fetch('/api/auth/login', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username: u, password: p}) });
            if (res.ok) checkAuth(); else { document.getElementById('auth-error').innerText = 'Неправильний логін/пароль!'; document.getElementById('auth-error').classList.remove('hide'); }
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
            let chats = await res.json();
            let cl = document.getElementById('chat-list');
            cl.innerHTML = '';
            chats.forEach(c => {
                cl.innerHTML += `<div class="p-3 hover:bg-slate-800/50 rounded-xl cursor-pointer truncate text-sm text-slate-300 transition" onclick="openChat('${c._id}')"><i class="far fa-comment-alt mr-2 opacity-50"></i>${c.title || "Новий чат"}</div>`;
            });
        }

        async function newChat() {
            let res = await fetch('/api/chats', { method: 'POST' });
            let chat = await res.json();
            currentChatId = chat._id;
            let box = document.getElementById('chat-box');
            box.innerHTML = `<div class="flex flex-col items-center justify-center h-full text-slate-500 opacity-60"><i class="fas fa-robot text-5xl mb-4"></i><h2 class="text-xl">Новий чат створено</h2></div>`;
            loadChats();
        }

        async function openChat(id) {
            currentChatId = id;
            let res = await fetch(`/api/chats/${id}`);
            let chat = await res.json();
            let box = document.getElementById('chat-box');
            box.innerHTML = '';
            if(chat.messages.length === 0) {
                 box.innerHTML = `<div class="flex flex-col items-center justify-center h-full text-slate-500 opacity-60"><i class="fas fa-comment-dots text-5xl mb-4"></i><h2 class="text-xl">Тут поки пусто, бро</h2></div>`;
            }
            chat.messages.forEach(m => {
                let isUser = m.role === 'user';
                box.innerHTML += `
                    <div class="flex ${isUser ? 'justify-end' : 'justify-start'} w-full">
                        <div class="${isUser ? 'message-user max-w-[70%]' : 'message-bot max-w-[85%]'} text-sm leading-relaxed whitespace-pre-wrap">
                            ${isUser ? '' : '<div class="text-primary text-xs font-bold mb-1 flex items-center gap-1"><i class="fas fa-robot"></i> SofterX</div>'}
                            ${m.content}
                        </div>
                    </div>`;
            });
            box.scrollTop = box.scrollHeight;
        }

        async function sendMessage() {
            if (!currentChatId) await newChat();
            let input = document.getElementById('msg-input');
            let text = input.value.trim();
            if (!text) return;
            
            input.value = '';
            let box = document.getElementById('chat-box');
            // Remove empty state if exists
            if(box.innerHTML.includes("Тут поки пусто") || box.innerHTML.includes("Йоу! Готовий")) box.innerHTML = '';
            
            box.innerHTML += `
                <div class="flex justify-end w-full">
                    <div class="message-user max-w-[70%] text-sm whitespace-pre-wrap">${text}</div>
                </div>`;
            box.scrollTop = box.scrollHeight;
            let model = document.getElementById('model-select').value;
            
            let loadingId = 'load-' + Date.now();
            box.innerHTML += `
                <div id="${loadingId}" class="flex justify-start w-full">
                    <div class="message-bot text-primary flex items-center gap-2"><i class="fas fa-circle-notch fa-spin"></i> SofterX друкує...</div>
                </div>`;
            box.scrollTop = box.scrollHeight;

            let res = await fetch(`/api/chats/${currentChatId}/message`, {
                method: 'POST', headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ message: text, model_id: model })
            });
            let data = await res.json();
            
            document.getElementById(loadingId).remove();
            box.innerHTML += `
                <div class="flex justify-start w-full">
                    <div class="message-bot max-w-[85%] text-sm leading-relaxed whitespace-pre-wrap">
                        <div class="text-primary text-xs font-bold mb-1 flex items-center gap-1"><i class="fas fa-robot"></i> SofterX</div>
                        ${data.response || data.error}
                    </div>
                </div>`;
            box.scrollTop = box.scrollHeight;
            loadChats();
        }

        /* ADMIN SPA LOGIC */
        function switchTab(tab) {
            document.getElementById('tab-ai').classList.add('hide');
            document.getElementById('tab-users').classList.add('hide');
            document.getElementById('tab-btn-ai').classList.remove('active', 'text-primary');
            document.getElementById('tab-btn-users').classList.remove('active', 'text-primary');
            document.getElementById('tab-btn-ai').classList.add('text-slate-400');
            document.getElementById('tab-btn-users').classList.add('text-slate-400');
            
            document.getElementById('tab-' + tab).classList.remove('hide');
            document.getElementById('tab-btn-' + tab).classList.add('active', 'text-primary');
            document.getElementById('tab-btn-' + tab).classList.remove('text-slate-400');
            
            if (tab === 'users') loadAdminUsers();
        }

        async function openAdmin() {
            let res = await fetch('/api/admin/config');
            adminConfig = await res.json();
            renderModelsUI();
            document.getElementById('admin-modal').classList.remove('hide');
            switchTab('ai');
        }

        // Рендер всього списку моделей
        function renderModelsUI() {
            let container = document.getElementById('models-admin-container');
            container.innerHTML = '';
            
            adminConfig.models.forEach((m, mIdx) => {
                let tokensHtml = '';
                (m.tokens || []).forEach((t, tIdx) => {
                    tokensHtml += `
                        <div class="flex gap-2 items-center mb-2 bg-slate-900/50 p-2 rounded-xl border border-slate-700/50">
                            <input type="text" placeholder="sk-..." value="${t.token}" oninput="updateToken(${mIdx}, ${tIdx}, 'token', this.value)" class="input-soft flex-1 text-sm font-mono">
                            <input type="text" placeholder="Комент (напр. 'Запасний')" value="${t.comment}" oninput="updateToken(${mIdx}, ${tIdx}, 'comment', this.value)" class="input-soft w-1/3 text-sm">
                            <button onclick="deleteToken(${mIdx}, ${tIdx})" class="w-10 h-10 rounded-xl bg-red-500/10 text-red-400 hover:bg-red-500 hover:text-white transition flex items-center justify-center" title="Видалити токен"><i class="fas fa-trash-alt"></i></button>
                        </div>
                    `;
                });

                container.innerHTML += `
                    <div class="bg-slate-800/40 p-6 rounded-2xl border border-slate-600/50 shadow-lg relative group">
                        <button onclick="deleteModel(${mIdx})" class="absolute top-6 right-6 text-slate-500 hover:text-red-400 transition text-xl" title="Видалити всю модель"><i class="fas fa-trash"></i></button>
                        <div class="grid grid-cols-2 gap-4 mb-4 pr-10">
                            <div>
                                <label class="text-xs text-slate-400 mb-1 block">Назва в меню (Display Name)</label>
                                <input type="text" value="${m.display_name}" oninput="updateModel(${mIdx}, 'display_name', this.value)" class="input-soft w-full">
                            </div>
                            <div>
                                <label class="text-xs text-slate-400 mb-1 block">Системний ID</label>
                                <input type="text" value="${m.id}" oninput="updateModel(${mIdx}, 'id', this.value)" class="input-soft w-full">
                            </div>
                            <div>
                                <label class="text-xs text-slate-400 mb-1 block">API Endpoint URL</label>
                                <input type="text" value="${m.api_url}" oninput="updateModel(${mIdx}, 'api_url', this.value)" class="input-soft w-full text-sm">
                            </div>
                            <div>
                                <label class="text-xs text-slate-400 mb-1 block">Real Model Name (напр. gpt-4)</label>
                                <input type="text" value="${m.api_model}" oninput="updateModel(${mIdx}, 'api_model', this.value)" class="input-soft w-full text-sm">
                            </div>
                        </div>
                        
                        <div class="mt-4 pt-4 border-t border-slate-700/50">
                            <div class="flex justify-between items-center mb-3">
                                <h4 class="text-sm font-bold text-slate-300"><i class="fas fa-key text-primary mr-2"></i>Токени доступу</h4>
                                <button onclick="addToken(${mIdx})" class="text-xs bg-slate-700 text-white px-3 py-1 rounded-lg hover:bg-primary hover:text-deepblue transition">➕ Додати токен</button>
                            </div>
                            <div class="space-y-2">
                                ${tokensHtml}
                                ${(!m.tokens || m.tokens.length === 0) ? '<div class="text-xs text-red-400 italic">Немає токенів. Модель не буде працювати!</div>' : ''}
                            </div>
                        </div>
                    </div>`;
            });
        }

        // Функції для оновлення JSON об'єкта в пам'яті
        function updateModel(mIdx, field, val) { adminConfig.models[mIdx][field] = val; }
        function updateToken(mIdx, tIdx, field, val) { adminConfig.models[mIdx].tokens[tIdx][field] = val; }
        function addModel() { 
            adminConfig.models.push({id: `model-${Date.now()}`, display_name: "Нова модель", api_url: "https://api.openai.com/v1/chat/completions", api_model: "gpt-3.5-turbo", tokens: []}); 
            renderModelsUI(); 
        }
        function deleteModel(mIdx) { if(confirm('Знести цю модель?')) { adminConfig.models.splice(mIdx, 1); renderModelsUI(); } }
        function addToken(mIdx) { adminConfig.models[mIdx].tokens = adminConfig.models[mIdx].tokens || []; adminConfig.models[mIdx].tokens.push({token: '', comment: ''}); renderModelsUI(); }
        function deleteToken(mIdx, tIdx) { adminConfig.models[mIdx].tokens.splice(tIdx, 1); renderModelsUI(); }

        async function saveAdminConfigs() {
            await fetch('/api/admin/config', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(adminConfig) });
            loadModels(); // Оновлюємо випадаючий список в чаті
            alert('Конфіги збережено, бро! Все чітко.');
        }

        async function loadAdminUsers() {
            let res = await fetch('/api/admin/users');
            let users = await res.json();
            let tb = document.getElementById('users-table-body');
            tb.innerHTML = '';
            users.forEach(u => {
                tb.innerHTML += `
                    <tr class="hover:bg-slate-700/20 transition">
                        <td class="p-4 text-xs text-slate-500 font-mono">${u._id}</td>
                        <td class="p-4 font-bold text-white">${u.username}</td>
                        <td class="p-4">
                            <select class="input-soft p-1 text-sm w-full" onchange="updateUser('${u._id}', 'role', this.value)">
                                <option value="user" ${u.role === 'user' ? 'selected' : ''}>User</option>
                                <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option>
                            </select>
                        </td>
                        <td class="p-4 space-x-3">
                            <button onclick="changePassword('${u._id}')" class="text-primary hover:text-white transition" title="Змінити пароль"><i class="fas fa-key"></i></button>
                            <button onclick="deleteUser('${u._id}')" class="text-red-400 hover:text-white transition" title="Видалити юзера"><i class="fas fa-trash"></i></button>
                        </td>
                    </tr>`;
            });
        }

        async function updateUser(id, field, value) {
            let payload = {}; payload[field] = value;
            await fetch(`/api/admin/users/${id}`, { method: 'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
        }
        async function changePassword(id) { let newPass = prompt("Введи новий пароль:"); if (newPass) { await updateUser(id, 'password', newPass); alert('Пароль оновлено!'); } }
        async function deleteUser(id) { if (confirm("Точно знести юзера?")) { await fetch(`/api/admin/users/${id}`, { method: 'DELETE' }); loadAdminUsers(); } }

        checkAuth();
    </script>
</body>
</html>
"""

# --- МАРШРУТИ АВТОРИЗАЦІЇ ---
@app.route('/')
def index(): return render_template_string(HTML_TEMPLATE)

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    if not data.get('username') or not data.get('password'): return jsonify({"error": "Пусті поля!"}), 400
    if users_col.find_one({"username": data['username']}): return jsonify({"error": "Нік зайнятий!"}), 400
    user_id = users_col.insert_one({"username": data['username'], "password": generate_password_hash(data['password']), "role": "user"}).inserted_id
    session['user_id'] = str(user_id)
    return jsonify({"success": True})

@app.route('/api/auth/login', methods=['POST'])
def login():
    user = users_col.find_one({"username": request.json.get('username')})
    if user and check_password_hash(user['password'], request.json.get('password')):
        session['user_id'] = str(user['_id'])
        return jsonify({"success": True})
    return jsonify({"error": "Bad login"}), 401

@app.route('/api/auth/me', methods=['GET'])
def auth_me():
    if 'user_id' not in session: return jsonify({"error": "No"}), 401
    user = users_col.find_one({"_id": ObjectId(session['user_id'])})
    if not user: return jsonify({"error": "No"}), 401
    return jsonify({"username": user['username'], "role": user.get('role', 'user')})

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    return jsonify({"success": True})

# --- МАРШРУТИ ЧАТУ ---
@app.route('/api/models', methods=['GET'])
def get_models():
    conf = settings_col.find_one({"type": "ai_config"})
    if not conf: return jsonify([])
    return jsonify([{"id": m["id"], "display_name": m["display_name"]} for m in conf.get('models', [])])

@app.route('/api/chats', methods=['GET', 'POST'])
def handle_chats():
    if 'user_id' not in session: return jsonify({}), 401
    if request.method == 'POST':
        chat_id = chats_col.insert_one({"user_id": session['user_id'], "title": "Новий чат", "messages": [], "created_at": datetime.utcnow()}).inserted_id
        return jsonify({"_id": str(chat_id)})
    chats = list(chats_col.find({"user_id": session['user_id']}).sort("created_at", -1))
    return jsonify(json.loads(json.dumps(chats, cls=JSONEncoder)))

@app.route('/api/chats/<chat_id>', methods=['GET'])
def get_chat(chat_id):
    chat = chats_col.find_one({"_id": ObjectId(chat_id), "user_id": session.get('user_id')})
    return jsonify(json.loads(json.dumps(chat, cls=JSONEncoder)))

@app.route('/api/chats/<chat_id>/message', methods=['POST'])
def send_message(chat_id):
    if 'user_id' not in session: return jsonify({}), 401
    data = request.json
    user_msg, model_id = data.get('message'), data.get('model_id', 'zx-1')

    chat = chats_col.find_one({"_id": ObjectId(chat_id), "user_id": session['user_id']})
    if not chat: return jsonify({"error": "404"}), 404

    messages = chat.get('messages', [])
    messages.append({"role": "user", "content": user_msg})
    title = chat.get('title')
    if title == "Новий чат" or not title: title = user_msg[:25] + "..."

    conf = settings_col.find_one({"type": "ai_config"})
    target_model = next((m for m in conf.get('models', []) if m['id'] == model_id), None)
    if not target_model or not target_model.get('tokens'): return jsonify({"error": "Бро, для цієї моделі адмін не прописав токени!"})

    system_prompt = {"role": "system", "content": "Ти — SofterX, AI-бро. Спілкуєшся українською з суржиком (тіпо, шарю) та англ. словами (bro, easy, chill). Ти сеньйор-прогер, пояснюєш баги просто і зрозуміло."}
    api_messages = [system_prompt] + messages
    ai_response_text = None

    # РОТАЦІЯ ТОКЕНІВ (Оновлена під словники)
    for t_obj in target_model['tokens']:
        token = t_obj.get('token', '').strip()
        if not token: continue # Пропускаємо пусті поля
        try:
            res = requests.post(
                target_model['api_url'],
                json={"model": target_model['api_model'], "messages": api_messages, "temperature": 0.7},
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                timeout=20
            )
            if res.status_code == 200:
                ai_response_text = res.json()['choices'][0]['message']['content']
                break # Токен спрацював, виходимо!
        except Exception: continue

    if not ai_response_text: ai_response_text = "Сорі, бро, всі токени для цієї моделі відкинулись (ліміт або бан)! Пінгни адміна."
    messages.append({"role": "assistant", "content": ai_response_text})
    chats_col.update_one({"_id": ObjectId(chat_id)}, {"$set": {"messages": messages, "title": title}})
    return jsonify({"response": ai_response_text})

# --- МАРШРУТИ АДМІНКИ ---
def is_admin():
    if 'user_id' not in session: return False
    u = users_col.find_one({"_id": ObjectId(session['user_id'])})
    return u and u.get('role') == 'admin'

@app.route('/api/admin/config', methods=['GET', 'POST'])
def admin_config():
    if not is_admin(): return jsonify({"error": "No access"}), 403
    if request.method == 'GET':
        return jsonify(json.loads(json.dumps(settings_col.find_one({"type": "ai_config"}), cls=JSONEncoder)))
    settings_col.update_one({"type": "ai_config"}, {"$set": {"models": request.json.get('models', [])}})
    return jsonify({"success": True})

@app.route('/api/admin/users', methods=['GET'])
def admin_users():
    if not is_admin(): return jsonify({"error": "No access"}), 403
    return jsonify(json.loads(json.dumps(list(users_col.find({}, {"password": 0})), cls=JSONEncoder)))

@app.route('/api/admin/users/<user_id>', methods=['PUT', 'DELETE'])
def admin_edit_user(user_id):
    if not is_admin(): return jsonify({"error": "No access"}), 403
    if request.method == 'DELETE':
        users_col.delete_one({"_id": ObjectId(user_id)})
        chats_col.delete_many({"user_id": user_id}) 
        return jsonify({"success": True})
    if request.method == 'PUT':
        update_data = {}
        if 'role' in request.json: update_data['role'] = request.json['role']
        if 'password' in request.json: update_data['password'] = generate_password_hash(request.json['password'])
        if update_data: users_col.update_one({"_id": ObjectId(user_id)}, {"$set": update_data})
        return jsonify({"success": True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
