import sys
import os
import time
import threading
import queue
import json
import uuid
import webbrowser
import socket
import subprocess
import urllib.request
import urllib.parse
import re
import logging
from flask import Flask, request, jsonify, render_template, Response, send_file
import flask.cli
from flask_cors import CORS

# Desativa logs verbosos do Werkzeug
flask.cli.show_server_banner = lambda *args: None
logging.getLogger('werkzeug').setLevel(logging.ERROR)

from logic import listar_musicas, baixar_midia_pro, FFMPEG_DIR

app = Flask(__name__, template_folder='templates')
CORS(app)

DEFAULT_DIR = os.path.join(os.path.expanduser('~'), 'Music')
if os.path.exists(DEFAULT_DIR):
    current_download_dir = DEFAULT_DIR
else:
    current_download_dir = os.path.join(os.getcwd(), 'downloads')
    os.makedirs(current_download_dir, exist_ok=True)

sessions = {}
cancel_events = {}
active_downloads_count = 0
active_downloads_lock = threading.Lock()

# Controle do Ciclo de Vida do Aplicativo
first_client_connected = False
last_heartbeat = time.time()
shutdown_timer = None

@app.route('/favicon.ico')
@app.route('/templates/icone.ico')
def favicon():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ico_path = os.path.join(base_dir, 'templates', 'icone.ico')
    if os.path.exists(ico_path):
        return send_file(ico_path, mimetype='image/x-icon')
    return ('', 204)

@app.route('/api/heartbeat', methods=['GET'])
def heartbeat():
    global last_heartbeat, first_client_connected
    first_client_connected = True
    last_heartbeat = time.time()
    return '', 200

@app.route('/')
def index():
    global first_client_connected, last_heartbeat
    first_client_connected = True
    last_heartbeat = time.time()
    return render_template('index.html')

USER_HOME = os.path.expanduser('~')
PRESET_DIRS = {
    'music': os.path.join(USER_HOME, 'Music'),
    'downloads': os.path.join(USER_HOME, 'Downloads'),
    'desktop': os.path.join(USER_HOME, 'Desktop'),
}

porta_ativa_global = 5000

@app.route('/api/open-folder', methods=['POST'])
def open_folder():
    global current_download_dir
    try:
        pasta = current_download_dir if os.path.exists(current_download_dir) else os.getcwd()
        os.startfile(pasta)
        return jsonify({'status': 'ok'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download-file', methods=['GET'])
def download_file():
    filename = request.args.get('filename')
    if not filename:
        return jsonify({'error': 'Arquivo não informado.'}), 400
    safe_name = os.path.basename(filename)
    pastas_busca = [
        current_download_dir,
        os.path.join(USER_HOME, 'Music'),
        os.path.join(USER_HOME, 'Downloads'),
        os.path.join(USER_HOME, 'Desktop'),
        os.getcwd()
    ]
    for pasta in pastas_busca:
        if not os.path.exists(pasta):
            continue
        candidato = os.path.join(pasta, safe_name)
        if os.path.exists(candidato):
            return send_file(candidato, as_attachment=True, download_name=safe_name)
    return jsonify({'error': f'Arquivo {safe_name} não encontrado.'}), 404

@app.route('/api/get-directory', methods=['GET'])
def get_directory():
    return jsonify({
        'directory': current_download_dir,
        'presets': {k: v for k, v in PRESET_DIRS.items() if os.path.exists(v)}
    }), 200

@app.route('/api/set-directory', methods=['POST'])
def set_directory():
    global current_download_dir
    data = request.get_json(silent=True) or {}
    preset = data.get('preset')
    custom = data.get('directory')

    if preset and preset in PRESET_DIRS:
        target = PRESET_DIRS[preset]
        if os.path.exists(target):
            current_download_dir = os.path.normpath(target)
            return jsonify({'directory': current_download_dir}), 200

    if custom and os.path.exists(custom):
        current_download_dir = os.path.normpath(custom)
        return jsonify({'directory': current_download_dir}), 200

    return jsonify({'directory': current_download_dir}), 200

def abrir_seletor_pastas_nativo(diretorio_inicial):
    """
    Abre o diálogo moderno do Windows Explorer (IFileDialog via Tkinter)
    em um subprocesso dedicado, garantindo que a janela apareça em primeiro plano (TopMost)
    acima do navegador.
    """
    try:
        py_script = """
import sys
import tkinter as tk
from tkinter import filedialog

root = tk.Tk()
root.overrideredirect(True)
root.geometry("1x1+0+0")
root.attributes('-alpha', 0.0)
root.attributes('-topmost', True)
root.update()
root.lift()
root.focus_force()

escolha = filedialog.askdirectory(
    initialdir=sys.argv[1],
    title="SoundPro - Selecionar Pasta de Destino",
    parent=root
)
root.destroy()
if escolha:
    print(escolha, end='')
"""
        res = subprocess.run(
            [sys.executable, '-c', py_script, diretorio_inicial],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120
        )
        escolha = (res.stdout or '').strip()
        if escolha and os.path.exists(escolha):
            return os.path.normpath(escolha)
        if res.returncode == 0 and escolha == '':
            return diretorio_inicial
    except Exception:
        pass

    return diretorio_inicial

@app.route('/api/select-directory', methods=['POST'])
def select_directory():
    global current_download_dir
    caminho = abrir_seletor_pastas_nativo(current_download_dir)
    if caminho:
        current_download_dir = os.path.normpath(caminho)
    return jsonify({'directory': current_download_dir}), 200

@app.route('/api/browse-folders', methods=['GET'])
def browse_folders():
    """Lista pastas reais do computador para navegação direta pela interface web."""
    req_path = request.args.get('path', '').strip()
    if not req_path or not os.path.exists(req_path) or not os.path.isdir(req_path):
        target = current_download_dir if os.path.exists(current_download_dir) else USER_HOME
    else:
        target = os.path.normpath(req_path)

    parent = os.path.dirname(target)
    if parent == target:
        parent = ''

    folders = []
    try:
        with os.scandir(target) as it:
            for entry in it:
                if entry.is_dir(follow_symlinks=False):
                    name = entry.name
                    if name.startswith('.') or name.startswith('$'):
                        continue
                    folders.append({
                        'name': name,
                        'path': os.path.normpath(entry.path)
                    })
        folders.sort(key=lambda x: x['name'].lower())
    except PermissionError:
        return jsonify({'error': 'Sem permissão para acessar esta pasta.'}), 403
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    drives = []
    for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        drive_path = f"{letter}:\\"
        if os.path.exists(drive_path):
            drives.append({'name': f"Disco ({letter}:)", 'path': drive_path})

    shortcuts = [
        {'name': 'Músicas', 'path': PRESET_DIRS['music']},
        {'name': 'Downloads', 'path': PRESET_DIRS['downloads']},
        {'name': 'Desktop', 'path': PRESET_DIRS['desktop']},
        {'name': 'Usuário', 'path': USER_HOME},
    ]
    shortcuts = [s for s in shortcuts if os.path.exists(s['path'])]

    return jsonify({
        'current_path': target,
        'parent_path': parent,
        'folders': folders,
        'shortcuts': shortcuts,
        'drives': drives,
        'selected_dir': current_download_dir
    }), 200

@app.route('/api/playlist-info', methods=['GET'])
def get_playlist_info():
    pid = request.args.get('id')
    if not pid:
        return jsonify({'error': 'Insira uma URL ou ID válido.'}), 400

    try:
        dados = listar_musicas(pid)
        return jsonify(dados), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download-single', methods=['POST'])
def download_single():
    global active_downloads_count
    data = request.get_json(silent=True) or {}
    track = data.get('track')
    custom_dir = data.get('directory') or current_download_dir
    formato = data.get('format', 'mp3')

    if not track:
        return jsonify({'error': 'Dados da faixa não informados.'}), 400

    with active_downloads_lock:
        active_downloads_count += 1

    try:
        caminho_final = baixar_midia_pro(track, custom_dir, formato=formato)
        nome_arquivo = os.path.basename(caminho_final)
        return jsonify({
            'status': 'sucesso',
            'filename': nome_arquivo,
            'download_url': f"/api/download-file?filename={urllib.parse.quote(nome_arquivo)}"
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        with active_downloads_lock:
            active_downloads_count = max(0, active_downloads_count - 1)

@app.route('/api/start-batch', methods=['POST'])
def start_batch():
    global active_downloads_count
    data = request.get_json(silent=True) or {}
    tracks = data.get('tracks', [])
    destino = data.get('directory') or current_download_dir
    formato = data.get('format', 'mp3')

    if not tracks:
        return jsonify({'error': 'Lista de faixas vazia.'}), 400

    task_id = str(uuid.uuid4())
    q = queue.Queue()
    cancel_event = threading.Event()

    sessions[task_id] = q
    cancel_events[task_id] = cancel_event

    def worker():
        global active_downloads_count
        with active_downloads_lock:
            active_downloads_count += 1

        try:
            total = len(tracks)
            for i, track in enumerate(tracks):
                if cancel_event.is_set():
                    q.put({'status': 'cancelled', 'message': 'Download cancelado.'})
                    break
                try:
                    q.put({
                        'status': 'downloading',
                        'current': i + 1,
                        'total': total,
                        'track_id': track.get('id'),
                        'track_title': track.get('title'),
                        'track_artist': track.get('artist'),
                        'track_thumbnail': track.get('thumbnail'),
                        'format': formato.upper(),
                        'percent': int(((i) / total) * 100)
                    })
                    caminho_gerado = baixar_midia_pro(track, destino, formato=formato)
                    nome_arquivo = os.path.basename(caminho_gerado)
                    q.put({
                        'status': 'track_finished',
                        'current': i + 1,
                        'total': total,
                        'track_id': track.get('id'),
                        'track_title': track.get('title'),
                        'filename': nome_arquivo,
                        'download_url': f"/api/download-file?filename={urllib.parse.quote(nome_arquivo)}"
                    })
                except Exception as err:
                    q.put({
                        'status': 'track_error',
                        'current': i + 1,
                        'total': total,
                        'track_id': track.get('id'),
                        'track_title': track.get('title'),
                        'message': str(err)
                    })

            if not cancel_event.is_set():
                q.put({
                    'status': 'finished',
                    'current': total,
                    'total': total,
                    'percent': 100
                })
        finally:
            with active_downloads_lock:
                active_downloads_count = max(0, active_downloads_count - 1)

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({'task_id': task_id}), 200

@app.route('/api/cancel-batch', methods=['POST'])
def cancel_batch():
    data = request.get_json(silent=True) or {}
    task_id = data.get('task_id')
    if task_id and task_id in cancel_events:
        cancel_events[task_id].set()
        return jsonify({'status': 'cancel_requested'}), 200
    return jsonify({'error': 'Tarefa não encontrada'}), 404

@app.route('/api/stream-progress/<task_id>')
def stream_progress(task_id):
    def event_stream():
        q = sessions.get(task_id)
        if not q:
            yield f"data: {json.dumps({'status': 'error', 'message': 'Sessão não encontrada'})}\n\n"
            return
        while True:
            msg = q.get()
            yield f"data: {json.dumps(msg)}\n\n"
            if msg.get('status') in ['finished', 'cancelled', 'error']:
                sessions.pop(task_id, None)
                cancel_events.pop(task_id, None)
                break
    return Response(event_stream(), mimetype='text/event-stream')

def encontrar_porta_livre(porta_padrao=5000, max_tentativas=100):
    """Encontra uma porta TCP local disponível automaticamente."""
    for porta in range(porta_padrao, porta_padrao + max_tentativas):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('0.0.0.0', porta))
                return porta
        except OSError:
            continue
    return porta_padrao

def abrir_navegador_quando_pronto(port):
    """
    Sonda ativamente a inicialização do Flask e só abre o navegador
    quando o servidor estiver de fato respondendo com sucesso.
    Evita telas de 'Conexão Recusada' ou travamentos.
    """
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):  # até 30 segundos de sondagem
        time.sleep(0.5)
        try:
            req = urllib.request.Request(f"{url}/api/heartbeat")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                if resp.status == 200:
                    webbrowser.open_new(url)
                    return
        except Exception:
            pass
    # Caso atinja o limite, tenta abrir de qualquer forma
    webbrowser.open_new(url)

if __name__ == '__main__':
    try:
        porta_ativa_global = encontrar_porta_livre(5000)
        threading.Thread(target=abrir_navegador_quando_pronto, args=(porta_ativa_global,), daemon=True).start()
        print(f"[*] SoundPro rodando em http://127.0.0.1:{porta_ativa_global}")
        app.run(host='127.0.0.1', port=porta_ativa_global, debug=False)
    except Exception as e:
        try:
            with open(os.path.join(os.path.expanduser('~'), 'soundpro_crash.log'), 'w', encoding='utf-8') as f:
                import traceback
                f.write(traceback.format_exc())
        except Exception:
            pass