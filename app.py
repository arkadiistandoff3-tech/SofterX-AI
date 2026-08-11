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
                    "tokens": [] 
                },
                {
                    "id": "zx-2",
                    "display_name": "ZX-2 (Smart)",
                    "api_url": "https://api.openai.com/v1/chat/completions",
                    "api_model": "gpt-4",
                    "tokens": []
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
            theme: { extend: { colors: { dark: '#1e1e2e', panel: '#181825', primary: '#cba6f7', textlight: '#cdd6f4' }}}
        }
    </script>
    <style>
        body { background-color: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI', sans-serif; }
        .hide { display: none !important; }
        .message-bot { background: #313244; padding: 1rem; border-radius: 12px; margin-bottom: 1rem; }
        .message-user { background: #45475a; padding: 1rem; border-radius: 12px; margin-bottom: 1rem; text-align: right; }
        .scrollbar-hide::-webkit-scrollbar { display: none; }
        .tab-btn.active { border-bottom: 2px solid #cba6f7; color: #cba6f7; }
    </style>
</head>
<body class="h-screen flex overflow-hidden">

    <!-- AUTH SCREEN -->
    <div id="auth-screen" class="absolute inset-0 z-50 flex items-center justify-center bg-dark hide">
        <div class="bg-panel p-8 rounded-xl shadow-lg w-96">
            <h1 class="text-3xl font-bold text-center text-primary mb-6">SofterX ID</h1>
            <div id="auth-error" class="text-red-400 text-sm mb-4 text-center hide"></div>
            <input type="text" id="auth-user" placeholder="Username" class="w-full bg-dark p-3 rounded mb-4 focus:outline-none focus:ring-2 focus:ring-primary">
            <input type="password" id="auth-pass" placeholder="Password" class="w-full bg-dark p-3 rounded mb-6 focus:outline-none focus:ring-2 focus:ring-primary">
            <button onclick="login()" class="w-full bg-primary text-panel font-bold py-3 rounded mb-2 hover:opacity-90 transition">Увійти</button>
            <button onclick="register()" class="w-full border border-primary text-primary font-bold py-3 rounded hover:bg-primary hover:text-panel transition">Реєстрація</button>
        </div>
    </div>

    <!-- SIDEBAR -->
    <div class="w-64 bg-panel h-full flex flex-col border-r border-gray-700">
        <div class="p-4 flex justify-between items-center border-b border-gray-700">
            <span class="font-bold text-xl text-primary"><i class="fas fa-robot mr-2"></i>SofterX</span>
            <button onclick="newChat()" class="text-gray-400 hover:text-white"><i class="fas fa-plus"></i></button>
        </div>
        <div id="chat-list" class="flex-1 overflow-y-auto p-2 space-y-2 scrollbar-hide"></div>
        <div class="p-4 border-t border-gray-700 space-y-2">
            <select id="model-select" class="w-full bg-dark text-sm p-2 rounded mb-2 outline-none border border-gray-600"></select>
            <button id="admin-btn" onclick="openAdmin()" class="w-full text-left p-2 rounded hover:bg-gray-700 hide text-sm"><i class="fas fa-cog mr-2"></i>Налаштування</button>
            <button onclick="logout()" class="w-full text-left p-2 rounded hover:bg-gray-700 text-sm text-red-400"><i class="fas fa-sign-out-alt mr-2"></i>Вийти</button>
        </div>
    </div>

    <!-- MAIN CHAT -->
    <div class="flex-1 flex flex-col h-full bg-dark relative">
        <div id="chat-box" class="flex-1 overflow-y-auto p-8 space-y-4">
            <div class="text-center text-gray-500 mt-20">
                <i class="fas fa-bolt text-5xl mb-4 text-primary opacity-50"></i>
                <h2 class="text-2xl font-bold">Йоу, бро! Чим допоможу?</h2>
            </div>
        </div>
        <div class="p-4 border-t border-gray-700 bg-dark">
            <div class="max-w-4xl mx-auto flex items-center bg-panel rounded-xl border border-gray-600 p-2">
                <input type="text" id="msg-input" placeholder="Напиши SofterX..." class="flex-1 bg-transparent p-2 outline-none" onkeypress="if(event.key === 'Enter') sendMessage()">
                <button onclick="sendMessage()" class="bg-primary text-panel p-2 rounded-lg ml-2 hover:opacity-90"><i class="fas fa-paper-plane"></i></button>
            </div>
        </div>
    </div>

    <!-- ADMIN MODAL -->
    <div id="admin-modal" class="absolute inset-0 z-50 flex items-center justify-center bg-black bg-opacity-80 hide">
        <div class="bg-panel p-6 rounded-xl w-3/4 max-h-[85vh] overflow-y-auto relative">
            <h2 class="text-2xl font-bold text-primary mb-4">Панель Керування</h2>
            
            <div class="flex border-b border-gray-700 mb-4 space-x-4">
                <button onclick="switchTab('ai')" id="tab-btn-ai" class="tab-btn active pb-2">AI Моделі & Токени</button>
                <button onclick="switchTab('users')" id="tab-btn-users" class="tab-btn pb-2 text-gray-400">Користувачі</button>
            </div>

            <!-- TAB 1: AI Configs -->
            <div id="tab-ai" class="space-y-4">
                <div id="models-admin-container" class="space-y-4"></div>
                <div class="mt-4 flex justify-end">
                    <button onclick="saveAdminConfigs()" class="px-4 py-2 bg-primary text-panel rounded font-bold">Зберегти Моделі</button>
                </div>
            </div>

            <!-- TAB 2: Users -->
            <div id="tab-users" class="hide space-y-4">
                <div class="overflow-x-auto">
                    <table class="w-full text-left text-sm border-collapse">
                        <thead>
                            <tr class="border-b border-gray-600">
                                <th class="p-2">ID</th>
                                <th class="p-2">Username</th>
                                <th class="p-2">Роль</th>
                                <th class="p-2">Дії</th>
                            </tr>
                        </thead>
                        <tbody id="users-table-body"></tbody>
                    </table>
                </div>
            </div>

            <button onclick="document.getElementById('admin-modal').classList.add('hide')" class="absolute top-4 right-4 text-gray-400 hover:text-white text-2xl"><i class="fas fa-times"></i></button>
        </div>
    </div>

    <script>
        let currentChatId = null;
        let currentUser = null;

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
                cl.innerHTML += `<div class="p-3 hover:bg-gray-700 rounded cursor-pointer truncate text-sm" onclick="openChat('${c._id}')">${c.title || "Новий чат"}</div>`;
            });
        }

        async function newChat() {
            let res = await fetch('/api/chats', { method: 'POST' });
            let chat = await res.json();
            currentChatId = chat._id;
            document.getElementById('chat-box').innerHTML = '';
            loadChats();
        }

        async function openChat(id) {
            currentChatId = id;
            let res = await fetch(`/api/chats/${id}`);
            let chat = await res.json();
            let box = document.getElementById('chat-box');
            box.innerHTML = '';
            chat.messages.forEach(m => {
                box.innerHTML += `<div class="${m.role === 'user' ? 'message-user' : 'message-bot'}">${m.content}</div>`;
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
            box.innerHTML += `<div class="message-user">${text}</div>`;
            box.scrollTop = box.scrollHeight;
            let model = document.getElementById('model-select').value;
            
            let loadingId = 'load-' + Date.now();
            box.innerHTML += `<div id="${loadingId}" class="message-bot text-primary"><i class="fas fa-spinner fa-spin"></i> SofterX фіксує...</div>`;
            box.scrollTop = box.scrollHeight;

            let res = await fetch(`/api/chats/${currentChatId}/message`, {
                method: 'POST', headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ message: text, model_id: model })
            });
            let data = await res.json();
            
            document.getElementById(loadingId).remove();
            box.innerHTML += `<div class="message-bot">${data.response || data.error}</div>`;
            box.scrollTop = box.scrollHeight;
            loadChats();
        }

        /* ADMIN TABS & LOGIC */
        function switchTab(tab) {
            document.getElementById('tab-ai').classList.add('hide');
            document.getElementById('tab-users').classList.add('hide');
            document.getElementById('tab-btn-ai').classList.remove('active', 'text-primary');
            document.getElementById('tab-btn-users').classList.remove('active', 'text-primary');
            document.getElementById('tab-btn-ai').classList.add('text-gray-400');
            document.getElementById('tab-btn-users').classList.add('text-gray-400');
            
            document.getElementById('tab-' + tab).classList.remove('hide');
            document.getElementById('tab-btn-' + tab).classList.add('active', 'text-primary');
            document.getElementById('tab-btn-' + tab).classList.remove('text-gray-400');
            
            if (tab === 'users') loadAdminUsers();
        }

        async function openAdmin() {
            let res = await fetch('/api/admin/config');
            let config = await res.json();
            let container = document.getElementById('models-admin-container');
            container.innerHTML = '';
            
            config.models.forEach((m, idx) => {
                container.innerHTML += `
                    <div class="bg-dark p-4 rounded border border-gray-600">
                        <h3 class="font-bold text-primary mb-2">${m.display_name} (${m.id})</h3>
                        <div class="grid grid-cols-2 gap-2 mb-2">
                            <input type="text" id="api_url_${idx}" value="${m.api_url}" class="bg-panel p-2 outline-none w-full">
                            <input type="text" id="api_model_${idx}" value="${m.api_model}" class="bg-panel p-2 outline-none w-full">
                        </div>
                        <textarea id="tokens_${idx}" placeholder="Токени через кому" class="w-full bg-panel p-2 h-20 outline-none mt-2">${(m.tokens || []).join(', ')}</textarea>
                    </div>`;
            });
            document.getElementById('admin-modal').classList.remove('hide');
            window._adminConfig = config;
            switchTab('ai');
        }

        async function saveAdminConfigs() {
            let config = window._adminConfig;
            config.models.forEach((m, idx) => {
                m.api_url = document.getElementById(`api_url_${idx}`).value;
                m.api_model = document.getElementById(`api_model_${idx}`).value;
                m.tokens = document.getElementById(`tokens_${idx}`).value.split(',').map(t => t.trim()).filter(t => t);
            });
            await fetch('/api/admin/config', { method: 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(config) });
            alert('Конфіги збережено!');
        }

        async function loadAdminUsers() {
            let res = await fetch('/api/admin/users');
            let users = await res.json();
            let tb = document.getElementById('users-table-body');
            tb.innerHTML = '';
            users.forEach(u => {
                tb.innerHTML += `
                    <tr class="border-b border-gray-700">
                        <td class="p-2 text-xs text-gray-500">${u._id}</td>
                        <td class="p-2 font-bold">${u.username}</td>
                        <td class="p-2">
                            <select id="role-${u._id}" class="bg-dark p-1 rounded" onchange="updateUser('${u._id}', 'role', this.value)">
                                <option value="user" ${u.role === 'user' ? 'selected' : ''}>User</option>
                                <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option>
                            </select>
                        </td>
                        <td class="p-2 space-x-2">
                            <button onclick="changePassword('${u._id}')" class="text-yellow-400 hover:underline text-xs"><i class="fas fa-key"></i> Пароль</button>
                            <button onclick="deleteUser('${u._id}')" class="text-red-400 hover:underline text-xs"><i class="fas fa-trash"></i> Видалити</button>
                        </td>
                    </tr>`;
            });
        }

        async function updateUser(id, field, value) {
            let payload = {}; payload[field] = value;
            await fetch(`/api/admin/users/${id}`, { method: 'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
        }

        async function changePassword(id) {
            let newPass = prompt("Введи новий пароль для цього юзера:");
            if (newPass) {
                await updateUser(id, 'password', newPass);
                alert('Пароль змінено!');
            }
        }

        async function deleteUser(id) {
            if (confirm("Точно видалити юзера та всі його чати?")) {
                await fetch(`/api/admin/users/${id}`, { method: 'DELETE' });
                loadAdminUsers();
            }
        }

        checkAuth();
    </script>
</body>
</html>
"""

# --- МАРШРУТИ АВТОРИЗАЦІЇ ---
@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    if not username or not password: return jsonify({"error": "Пусті поля!"}), 400
    if users_col.find_one({"username": username}): return jsonify({"error": "Нік зайнятий!"}), 400
    user_id = users_col.insert_one({"username": username, "password": generate_password_hash(password), "role": "user"}).inserted_id
    session['user_id'] = str(user_id)
    return jsonify({"success": True})

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    user = users_col.find_one({"username": data.get('username')})
    if user and check_password_hash(user['password'], data.get('password')):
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
    if title == "Новий чат" or not title: title = user_msg[:20] + "..."

    conf = settings_col.find_one({"type": "ai_config"})
    target_model = next((m for m in conf.get('models', []) if m['id'] == model_id), None)
    if not target_model or not target_model.get('tokens'): return jsonify({"error": "Немає токенів для моделі!"})

    system_prompt = {"role": "system", "content": "Ти — SofterX, AI-бро. Спілкуєшся українською з суржиком (тіпо, шарю) та англ. словами (bro, easy). Ти прогер (Python, JS)."}
    api_messages = [system_prompt] + messages
    ai_response_text = None

    for token in target_model['tokens']:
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
        except Exception: continue

    if not ai_response_text: ai_response_text = "Сорі, бро, токени здохли! Фіксіть!"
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
    users = list(users_col.find({}, {"password": 0})) # Віддаємо всіх без хешу паролів
    return jsonify(json.loads(json.dumps(users, cls=JSONEncoder)))

@app.route('/api/admin/users/<user_id>', methods=['PUT', 'DELETE'])
def admin_edit_user(user_id):
    if not is_admin(): return jsonify({"error": "No access"}), 403
    
    if request.method == 'DELETE':
        users_col.delete_one({"_id": ObjectId(user_id)})
        chats_col.delete_many({"user_id": user_id}) # Чистимо чати юзера
        return jsonify({"success": True})
        
    if request.method == 'PUT':
        update_data = {}
        if 'role' in request.json: update_data['role'] = request.json['role']
        if 'password' in request.json: update_data['password'] = generate_password_hash(request.json['password'])
        if update_data: users_col.update_one({"_id": ObjectId(user_id)}, {"$set": update_data})
        return jsonify({"success": True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
