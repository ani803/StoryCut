"""Storycut's loopback-only, single-project edit desk."""
import json
import os
import secrets
import sys
import threading
import traceback
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import engine
import local_models
import sequencing

ROOT = Path(__file__).parent
ASSETS = {
    '/static/editor.css': 'text/css',
    '/static/editor.js': 'text/javascript',
    '/static/valley.png': 'image/png',
    '/static/styles.png': 'image/png',
}
token = secrets.token_urlsafe(24)
paths = []
state = {'status': 'idle'}
project = None
result = None
cache = {}
vision_cache = {}
lock = threading.Lock()
cancelled = threading.Event()


def dialog(folder=False):
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    try:
        if folder:
            return filedialog.askdirectory(parent=root, title='Choose where to create the Storycut folder')
        return filedialog.askopenfilenames(parent=root, title='Select footage', filetypes=[
            ('Video', '*.mp4 *.mov *.mkv *.avi *.m4v *.webm *.mts *.mxf'), ('All', '*.*')])
    finally:
        root.destroy()


class Cancelled(Exception):
    pass


def progress(message):
    with lock:
        if cancelled.is_set():
            raise Cancelled()
        state.update(message=message)


def build(sources, brief):
    model = None
    warning = None
    if brief['ai']:
        progress('Checking Ollama models…')
        try:
            model = local_models.resolve(brief['model'])
        except ValueError as exc:
            warning = f'{exc} Used visual analysis and template scripts.'
    edit = engine.prepare(sources, brief['idea'], brief['style'], brief['seconds'],
                          bool(model), progress, cache, model, vision_cache)
    if warning:
        edit['warnings'].insert(0, warning)
    boards = []
    for route, cuts in enumerate(edit['plans']):
        progress(f'Preparing timeline {route + 1} of {len(engine.ROUTES)}')
        board = []
        for cut in cuts:
            shot = edit['shots'][cut['id']]
            media = edit['media'][shot['source']]
            board.append(dict(name=Path(media['path']).name, label=shot['label'],
                              thumb=shot['thumb'], length=cut['length'],
                              start=round(cut['start']/float(engine.F(media['fps'])), 2)))
        boards.append(board)
    view = {key: edit[key] for key in ('model', 'scripts', 'script_ai', 'warnings', 'ai', 'seconds')}
    view.update(id=secrets.token_hex(8), boards=boards, routes=engine.ROUTES,
                brief=brief, tip=engine.STYLES[brief['style']][2])
    return edit, view


def work(sources, brief):
    # Commit both representations together. A failed rebuild leaves the previous cut usable.
    global project, result
    try:
        edit, view = build(sources, brief)
        with lock:
            if cancelled.is_set():
                raise Cancelled()
            project, result = edit, view
            state.update(status='ready', message='')
    except Cancelled:
        with lock:
            state.update(status='ready' if result else 'idle', message='Build cancelled.')
    except Exception as exc:
        traceback.print_exc()
        with lock:
            state.update(status='error', message=str(exc))


def select_sources(new_paths):
    global paths, project, result
    paths = list(dict.fromkeys(new_paths))
    for path in list(cache):
        if path not in paths:
            del cache[path]
    if not paths:
        vision_cache.clear()
    project = result = None
    state.clear()
    state.update(status='idle')


def filenames():
    return [Path(path).name for path in paths]


def command(endpoint, data):
    if endpoint == '/sequence':
        with lock:
            if not result or result['id'] != data.get('id') or state['status'] == 'busy':
                raise ValueError('The cut changed. Reload and choose a completed cut.')
            view = result
        prompt, groups = sequencing.make_prompt(view, data)
        action = data.get('action')
        if action == 'preview':
            return dict(prompt=prompt, groups=groups, providers=sequencing.providers())
        if action == 'parse':
            reply = data.get('reply')
        elif action == 'api':
            reply = sequencing.request_ideas(data.get('provider'), prompt)
        else:
            raise ValueError('Choose a sequencing action.')
        return dict(ideas=sequencing.parse_ideas(reply, groups))
    if endpoint == '/models':
        return dict(models=local_models.discover())
    if endpoint == '/check':
        return dict(name=local_models.check(data['model']))
    if endpoint == '/preview':
        with lock:
            path = paths[data['index']]
        return engine.preview(path)
    with lock:
        if endpoint == '/status':
            return dict(**state, files=filenames(), result=result if state['status'] != 'busy' else None)
        if endpoint == '/cancel' and state['status'] == 'busy':
            cancelled.set()
            state.update(message='Stopping after the current operation…')
            return {}
        if state['status'] == 'busy':
            raise ValueError('Analysis in progress')
        if endpoint == '/pick':
            chosen = dialog()
            if chosen:
                combined = list(dict.fromkeys(paths + list(chosen)))
                if combined != paths:
                    select_sources(combined)
            return filenames()
        if endpoint == '/remove':
            updated = paths.copy()
            updated.pop(data['index'])
            select_sources(updated)
            return filenames()
        if endpoint == '/run':
            seconds = data['seconds']
            if not paths or type(seconds) != int or not 1 <= seconds <= 7200:
                raise ValueError('Choose footage and a duration of 1–7200 whole seconds.')
            if data['style'] not in engine.STYLES or not isinstance(data['idea'], str) or len(data['idea']) > 800:
                raise ValueError('Check the edit style and brief.')
            brief = dict(seconds=seconds, style=data['style'], idea=data['idea'],
                         model=data.get('model', 'auto'), ai=bool(data['ai']))
            cancelled.clear()
            state.clear()
            state.update(status='busy', message='Reading footage…', brief=brief)
            threading.Thread(target=work, args=(paths.copy(), brief), daemon=True).start()
            return {}
        if endpoint == '/export':
            if not result or data.get('id') != result['id']:
                raise ValueError('This cut changed in another tab. Reload to see the latest version.')
            dest = dialog(True)
            if not dest:
                return {}
            folder = Path(dest)/datetime.now().strftime('Storycut %Y%m%d-%H%M%S-%f')
            engine.export(project, data['route'], data['order'], data['script'], folder)
            if os.name == 'nt':
                try:
                    os.startfile(str(folder))
                except OSError:
                    pass  # Still report the saved path.
            return dict(folder=str(folder))
        raise ValueError('Unknown action.')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime=None):
        payload = data if mime else json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type', mime or 'application/json')
        self.send_header('Cache-Control', 'private, max-age=86400' if mime == 'image/png' else 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'")
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.headers.get('Host') != host:
            return self.send_error(404)
        if self.path in ASSETS:
            return self.reply((ROOT/self.path[1:]).read_bytes(), ASSETS[self.path])
        if self.path != '/' + token:
            return self.send_error(404)
        self.reply((ROOT/'index.html').read_bytes(), 'text/html;charset=utf-8')

    def do_POST(self):
        if (self.headers.get('Origin') != 'http://' + host or self.headers.get('Host') != host
                or self.headers.get('X-Key') != token):
            return self.send_error(403)
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size < 2000000:
                raise ValueError('Invalid request length')
            response = command(self.path, json.loads(self.rfile.read(size)))
        except Exception as exc:
            response = dict(error=str(exc) or 'Could not complete this action.')
        self.reply(response)


if __name__ == '__main__':
    select_sources([str(Path(p).resolve()) for p in sys.argv[1:]])
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    host = '127.0.0.1:' + str(server.server_port)
    url = 'http://' + host + '/' + token
    print('Open', url, '\nKeep this window open. Press Ctrl+C to exit.', flush=True)
    if not paths:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
