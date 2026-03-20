import os
import re
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import requests
from flask import Flask, g, jsonify, redirect, render_template, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'oficina.db'
UPLOAD_DIR = BASE_DIR / 'static' / 'uploads'
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
SECRET_PATH = os.getenv('TELEGRAM_SECRET_PATH', 'telegram-webhook').strip() or 'telegram-webhook'
PUBLIC_BASE_URL = os.getenv('PUBLIC_BASE_URL', '').rstrip('/')
ALLOWED_CHAT_IDS = {c.strip() for c in os.getenv('TELEGRAM_ALLOWED_CHAT_IDS', '').split(',') if c.strip()}

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = str(UPLOAD_DIR)


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute('''
        CREATE TABLE IF NOT EXISTS pecas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            origem TEXT NOT NULL,
            placa TEXT,
            nome_peca TEXT,
            fornecedor TEXT,
            local_estoque TEXT,
            observacoes TEXT,
            telegram_chat_id TEXT,
            telegram_message_id TEXT,
            telegram_user TEXT,
            image_path TEXT
        )
    ''')
    db.commit()
    db.close()


def save_record(data):
    db = get_db()
    db.execute('''
        INSERT INTO pecas (
            created_at, origem, placa, nome_peca, fornecedor, local_estoque,
            observacoes, telegram_chat_id, telegram_message_id, telegram_user, image_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        data.get('origem', 'manual'),
        data.get('placa', ''),
        data.get('nome_peca', ''),
        data.get('fornecedor', ''),
        data.get('local_estoque', ''),
        data.get('observacoes', ''),
        data.get('telegram_chat_id', ''),
        data.get('telegram_message_id', ''),
        data.get('telegram_user', ''),
        data.get('image_path', ''),
    ))
    db.commit()


def parse_caption(text: str):
    info = {
        'placa': '',
        'nome_peca': '',
        'fornecedor': '',
        'local_estoque': '',
        'observacoes': text.strip() if text else ''
    }
    if not text:
        return info

    patterns = {
        'placa': r'(?:placa|placa do carro)\s*[:=-]\s*([^|\n]+)',
        'nome_peca': r'(?:pe[çc]a|peca|item)\s*[:=-]\s*([^|\n]+)',
        'fornecedor': r'(?:fornecedor)\s*[:=-]\s*([^|\n]+)',
        'local_estoque': r'(?:local|estoque|prateleira)\s*[:=-]\s*([^|\n]+)',
        'observacoes': r'(?:obs|observa[çc][ãa]o|observacoes)\s*[:=-]\s*([^|\n]+)',
    }
    for key, pattern in patterns.items():
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if m:
            info[key] = m.group(1).strip()
    return info


def telegram_api(method, **kwargs):
    if not BOT_TOKEN:
        raise RuntimeError('TELEGRAM_BOT_TOKEN não configurado.')
    url = f'https://api.telegram.org/bot{BOT_TOKEN}/{method}'
    resp = requests.post(url, timeout=30, **kwargs)
    resp.raise_for_status()
    data = resp.json()
    if not data.get('ok'):
        raise RuntimeError(str(data))
    return data


def telegram_get_file(file_id: str):
    meta = telegram_api('getFile', json={'file_id': file_id})['result']
    file_path = meta['file_path']
    file_url = f'https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}'
    resp = requests.get(file_url, timeout=60)
    resp.raise_for_status()
    ext = Path(file_path).suffix or '.jpg'
    filename = f"telegram_{uuid.uuid4().hex}{ext}"
    full_path = UPLOAD_DIR / filename
    full_path.write_bytes(resp.content)
    return f'uploads/{filename}'


@app.route('/')
def index():
    q = request.args.get('q', '').strip()
    db = get_db()
    if q:
        like = f'%{q}%'
        rows = db.execute('''
            SELECT * FROM pecas
            WHERE placa LIKE ? OR nome_peca LIKE ? OR fornecedor LIKE ? OR local_estoque LIKE ? OR observacoes LIKE ?
            ORDER BY id DESC
        ''', (like, like, like, like, like)).fetchall()
    else:
        rows = db.execute('SELECT * FROM pecas ORDER BY id DESC').fetchall()
    return render_template('index.html', rows=rows, q=q, bot_configured=bool(BOT_TOKEN), webhook_url=(f'{PUBLIC_BASE_URL}/telegram/{SECRET_PATH}' if PUBLIC_BASE_URL and BOT_TOKEN else ''))


@app.route('/cadastro', methods=['POST'])
def cadastro_manual():
    image_path = ''
    file = request.files.get('foto')
    if file and file.filename:
        ext = Path(file.filename).suffix.lower() or '.jpg'
        filename = secure_filename(f'manual_{uuid.uuid4().hex}{ext}')
        dest = UPLOAD_DIR / filename
        file.save(dest)
        image_path = f'uploads/{filename}'
    save_record({
        'origem': 'manual',
        'placa': request.form.get('placa', '').strip().upper(),
        'nome_peca': request.form.get('nome_peca', '').strip(),
        'fornecedor': request.form.get('fornecedor', '').strip(),
        'local_estoque': request.form.get('local_estoque', '').strip(),
        'observacoes': request.form.get('observacoes', '').strip(),
        'image_path': image_path,
    })
    return redirect(url_for('index'))


@app.route('/api/pecas')
def api_pecas():
    rows = get_db().execute('SELECT * FROM pecas ORDER BY id DESC').fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/telegram/<secret>', methods=['POST'])
def telegram_webhook(secret):
    if secret != SECRET_PATH:
        return jsonify({'ok': False, 'error': 'segredo inválido'}), 403

    update = request.get_json(silent=True) or {}
    message = update.get('message') or update.get('edited_message') or {}
    if not message:
        return jsonify({'ok': True, 'ignored': 'sem mensagem'})

    chat_id = str((message.get('chat') or {}).get('id', ''))
    if ALLOWED_CHAT_IDS and chat_id not in ALLOWED_CHAT_IDS:
        return jsonify({'ok': True, 'ignored': 'chat não permitido'})

    photos = message.get('photo') or []
    if not photos:
        return jsonify({'ok': True, 'ignored': 'sem foto'})

    best = photos[-1]
    image_path = telegram_get_file(best['file_id'])
    caption = message.get('caption', '') or ''
    parsed = parse_caption(caption)
    user = message.get('from') or {}
    username = user.get('username') or user.get('first_name') or ''

    save_record({
        'origem': 'telegram',
        'placa': parsed['placa'].upper(),
        'nome_peca': parsed['nome_peca'],
        'fornecedor': parsed['fornecedor'],
        'local_estoque': parsed['local_estoque'],
        'observacoes': parsed['observacoes'],
        'telegram_chat_id': chat_id,
        'telegram_message_id': str(message.get('message_id', '')),
        'telegram_user': username,
        'image_path': image_path,
    })
    return jsonify({'ok': True})


@app.route('/configurar-webhook')
def configurar_webhook():
    if not BOT_TOKEN or not PUBLIC_BASE_URL:
        return jsonify({'ok': False, 'erro': 'Configure TELEGRAM_BOT_TOKEN e PUBLIC_BASE_URL antes.'}), 400
    webhook_url = f'{PUBLIC_BASE_URL}/telegram/{SECRET_PATH}'
    data = telegram_api('setWebhook', json={'url': webhook_url})
    return jsonify({'ok': True, 'webhook_url': webhook_url, 'telegram': data})


@app.route('/status')
def status():
    total = get_db().execute('SELECT COUNT(*) as c FROM pecas').fetchone()['c']
    return jsonify({
        'ok': True,
        'bot_configurado': bool(BOT_TOKEN),
        'public_base_url': PUBLIC_BASE_URL,
        'webhook_path': f'/telegram/{SECRET_PATH}',
        'total_pecas': total,
    })


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
