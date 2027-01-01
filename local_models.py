"""Ollama vision discovery and structured generation, restricted to loopback."""
import base64
import io
import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

BASE = 'http://127.0.0.1:11434/api/'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api(endpoint, body=None, timeout=5):
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + endpoint, payload, {'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as response:
            obj = json.load(response)
    except urllib.error.HTTPError as exc:
        message = exc.read(1000).decode(errors='replace')
        try:
            message = json.loads(message)['error']
        except (ValueError, KeyError, TypeError):
            pass
        raise ValueError(f'Ollama returned {exc.code}. {message}') from exc
    except TimeoutError as exc:
        raise ValueError('Ollama timed out. Try a smaller vision model or close other GPU apps.') from exc
    except OSError as exc:
        raise ValueError('Cannot reach Ollama. Start Ollama on this PC, then refresh.') from exc
    except ValueError as exc:
        raise ValueError('Invalid response from Ollama. Check the service on port 11434.') from exc
    if not isinstance(obj, dict):
        raise ValueError('Unexpected response from Ollama.')
    if obj.get('error'):
        raise ValueError(str(obj['error']))
    return obj


def remote(row):
    return any(row.get(k) for k in ('remote_host', 'remote_model', 'remote', 'cloud'))


def discover(requested='auto'):
    installed = api('tags').get('models', [])
    candidates = {}
    for row in installed:
        name = row.get('name') or row.get('model')
        if not name or 'cloud' in name.lower() or remote(row):
            continue
        if requested in ('auto', name):
            candidates[name] = row.get('digest')
    if not candidates:
        return []
    try:
        running = {r.get('name') or r.get('model') for r in api('ps').get('models', [])}
    except ValueError:
        running = set()

    def inspect(name):
        detail = api('show', {'model': name}, timeout=12)
        caps = detail.get('capabilities') or []
        if not remote(detail) and 'vision' in caps:
            return dict(name=name, running=name in running, thinking='thinking' in caps,
                        digest=candidates[name])

    choices = []
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        requests = [pool.submit(inspect, name) for name in candidates]
        for request in requests:
            try:
                model = request.result()
                if model:
                    choices.append(model)
            except ValueError as exc:
                errors.append(str(exc))
    if errors and not choices:
        raise ValueError('Could not inspect installed models. ' + errors[0])
    choices.sort(key=lambda x: (x['name'].lower() != 'gemma4:12b', not x['running'], x['name'].lower()))
    return choices


def resolve(requested):
    models = discover(requested)
    if models:
        return models[0]
    if requested != 'auto':
        raise ValueError('Selected model unavailable. Refresh and select a local vision model.')
    raise ValueError('No local vision model found. Install a vision model in Ollama, then refresh.')


def schema(**fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


COLOR = schema(color=dict(type='string'))
SHOT = schema(caption=dict(type='string'), fit=dict(type='number', minimum=0, maximum=1))
SCRIPT = schema(lines=dict(type='array', items=dict(type='string'), minItems=1, maxItems=4))


def generate(model, prompt, images=(), *, output=None):
    body = dict(model=model['name'], prompt=prompt, stream=False, format=output or 'json',
                keep_alive='5m', options=dict(temperature=.2 if images else .5, num_ctx=4096,
                                              num_predict=128 if images else 512))
    if images:
        body['images'] = list(images)
    if model.get('thinking'):
        body['think'] = False
    result = api('generate', body, timeout=300)
    try:
        value = json.loads(result['response'])
        if not isinstance(value, dict):
            raise TypeError()
        return value
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Model returned incomplete or invalid JSON. Test another vision model.') from exc


def check(requested):
    model = resolve(requested)
    buf = io.BytesIO()
    Image.new('RGB', (128, 128), 'red').save(buf, format='JPEG')
    answer = generate(model, 'Identify the solid color. Return JSON {"color":"one English color word"}.',
                      [base64.b64encode(buf.getvalue()).decode()], output=COLOR)
    if str(answer.get('color', '')).strip().lower() != 'red':
        raise ValueError('The model misidentified the test image. Try another vision model.')
    return model['name']
