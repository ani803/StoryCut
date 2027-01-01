import local_models
import json, webbrowser, sys, secrets, threading, traceback, os
from datetime import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import engine
token=secrets.token_urlsafe(24)
state={'status':'idle'}
cache={}
lock=threading.Lock()
def dialog(folder=False):
    import tkinter as tk
    from tkinter import filedialog
    root=tk.Tk()
    root.withdraw()
    root.attributes('-topmost',True)
    try:
        if folder:return filedialog.askdirectory(parent=root,title='Choose where to create the Storycut folder')
        return filedialog.askopenfilenames(parent=root,title='Select footage',filetypes=[('Video','*.mp4 *.mov *.mkv *.avi *.m4v *.webm *.mts *.mxf'),('All','*.*')])
    finally:root.destroy()

def work(paths,idea,style,seconds,ai,requested):
    global project
    try:
        model=None
        if ai:
            state.update(message='Checking Ollama models…')
            model=local_models.resolve(requested)
        for p in list(cache):
            if p not in paths:del cache[p]
        project=engine.prepare(paths,idea,style,seconds,ai,lambda m:state.update(message=m),cache,model)
        boards=[]
        for r in range(3):
            board=[]
            for c in engine.plan(project,r):
                s=project['shots'][c['id']]
                m=project['media'][s['source']]
                board.append(dict(name=Path(m['path']).name,label=s['label'],thumb=s['thumb'],length=c['length'],start=round(c['start']/float(engine.F(m['fps'])),2)))
            boards.append(board)
        state.update(status='ready',model=project['model'],boards=boards,scripts=project['scripts'],tip=engine.STYLES[style][2],warnings=project['warnings'],ai=project['ai'],seconds=seconds)
    except Exception as e:
        traceback.print_exc()
        state.update(status='error',message=str(e))
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,html=False):
        b=data if html else json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html;charset=utf-8' if html else 'application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(b)))
        self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path!='/'+token or self.headers.get('Host')!=host:return self.send_error(404)
        self.reply(Path(__file__).with_name('index.html').read_bytes(),True)
    def do_POST(self):
        global paths
        if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host or self.headers.get('X-Key')!=token:return self.send_error(403)
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<2000000:raise ValueError('Invalid request length')
            data=json.loads(self.rfile.read(size))
            if self.path=='/models':return self.reply(dict(models=local_models.discover()))
            if self.path=='/check':
                import io,base64
                from PIL import Image
                model=local_models.resolve(data['model'])
                buf=io.BytesIO()
                Image.new('RGB',(128,128),'red').save(buf,format='JPEG')
                result=local_models.generate(model,'Identify the solid color. Return JSON {"color":"one English color word"}.',[base64.b64encode(buf.getvalue()).decode()])
                if 'red' not in str(result.get('color','')).lower():raise ValueError('Unexpected vision response. Try a different model.')
                return self.reply(dict(name=model['name']))
            with lock:
                if self.path=='/status':return self.reply(state.copy())
                if state['status']=='busy':raise ValueError('Analysis in progress')
                if self.path=='/pick':
                    chosen=dialog()
                    if chosen:
                        paths=list(dict.fromkeys(chosen))
                        cache.clear();state.clear();state.update(status='idle')
                    return self.reply([Path(p).name for p in chosen])
                if self.path=='/run':
                    sec=int(data['seconds'])
                    if not paths or not 1<=sec<=7200:raise ValueError('Choose footage and 1–7200 seconds')
                    state.clear();state.update(status='busy',message='Reading footage…')
                    threading.Thread(target=work,args=(paths,data['idea'],data['style'],sec,data['ai'],data.get('model','auto')),daemon=True).start()
                    return self.reply({})
                if self.path=='/export' and state['status']=='ready':
                    dest=dialog(True)
                    if not dest:return self.reply({})
                    folder=Path(dest)/datetime.now().strftime('Storycut %Y%m%d-%H%M%S-%f')
                    engine.export(project,data['route'],data['order'],data['script'],folder)
                    if os.name=='nt':os.startfile(str(folder))
                    return self.reply(dict(folder=str(folder)))
                raise ValueError('Please analyse again')
        except Exception as e:self.reply(dict(error=str(e)))
if __name__=='__main__':
    paths=[str(Path(p).resolve()) for p in sys.argv[1:]]
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    url='http://'+host+'/'+token
    print('Open',url,'\nKeep this window open. Press Ctrl+C to exit.',flush=True)
    if not paths:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
