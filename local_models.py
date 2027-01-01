"""Discover vision-capable local Ollama models without loading weights."""
import json
import urllib.request
import urllib.error

BASE='http://127.0.0.1:11434/api/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def api(endpoint,body=None,timeout=5):
    payload=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request(BASE+endpoint,payload,{'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as f:
            obj=json.load(f)
    except urllib.error.HTTPError as e:
        raise ValueError('Ollama: '+e.read(500).decode(errors='replace')) from e
    except OSError as e:
        raise ValueError('Cannot reach Ollama. Open the Windows app and click Refresh. '+str(e)) from e
    if obj.get('error'):raise ValueError(str(obj['error']))
    return obj

def remote(row):
    return any(row.get(k) for k in ('remote_host','remote_model','remote','cloud'))

def discover():
    installed=api('tags').get('models',[])
    try:running={r.get('name') or r.get('model') for r in api('ps').get('models',[])}
    except ValueError:running=set()
    choices=[]
    for row in installed:
        name=row.get('name') or row.get('model')
        if not name or 'cloud' in name.lower() or remote(row):continue
        try:detail=api('show',{'model':name},timeout=12)
        except ValueError:continue
        caps=detail.get('capabilities') or []
        if remote(detail) or 'vision' not in caps:continue
        choices.append(dict(name=name,running=name in running,thinking='thinking' in caps))
    choices.sort(key=lambda x:(x['name'].lower()!='gemma4:12b',not x['running'],x['name'].lower()))
    return choices

def resolve(requested):
    models=discover()
    if not models:raise ValueError('No local vision model found. Check ollama list and update Ollama if needed. Or disable Local AI director.')
    if requested=='auto':return models[0]
    for model in models:
        if model['name']==requested:return model
    raise ValueError('Selected model is no longer available. Click Refresh and select another vision model.')

def generate(model,prompt,images=()):
    body=dict(model=model['name'],prompt=prompt,stream=False,format='json',
              options=dict(temperature=.35,num_ctx=4096,num_predict=512))
    if images:body['images']=list(images)
    if model.get('thinking'):body['think']=False
    return json.loads(api('generate',body,timeout=300)['response'])
