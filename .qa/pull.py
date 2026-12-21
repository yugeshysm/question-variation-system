"""Keep the local model transfer alive and check one answer after activation."""
from pathlib import Path
import time
import requests
import uuid

state=Path(__file__).with_name('reviewer-status.txt')
def update(msg):
    state.write_text(time.strftime('%Y-%m-%d %H:%M:%S ') + msg, encoding='utf8')
target='llama3.2:3b'
ollama='http://127.0.0.1:11434/api/'
api='http://127.0.0.1:4173/api/v1/'
import json
deadline=time.monotonic()+4*3600
last=0
update("Resuming download")
for attempt in range(6):
    try:
        with requests.post(ollama+'pull',json={'model':target},stream=True,timeout=(10,180)) as res:
            res.raise_for_status()
            for line in res.iter_lines(chunk_size=1):
                if time.monotonic()>deadline:
                    update("Transfer time limit reached")
                    raise SystemExit(1)
                if not line: continue
                data=json.loads(line)
                if 'error' in data:raise ValueError(data['error'])
                if time.monotonic()-last>10:
                    last=time.monotonic()
                    update(f"{data.get('status')} {data.get('completed',0)} of {data.get('total',0)} bytes")
                if data.get('status')=='success':break
        if target in [m['name'] for m in requests.get(ollama+'tags',timeout=10).json()['models']]:
            break
    except (requests.RequestException,ValueError) as exc:
        update("Download retry " + str(attempt+1)+" "+str(exc)[:160])
        time.sleep(25)
else:
    update("Download failed after retries")
    raise SystemExit(1)
update("Installed. Checking reviewer.")
try:
    if requests.get(api+'reviewer',timeout=10).json()['reviewer']!=target:
        raise ValueError('reviewer not selected')
    for _ in range(3):
        r=requests.post(api+'verify?blind=true',headers={'X-Job-ID':uuid.uuid4().hex},
            json={'question':'What is the capital of France?', 'generated_answer':'Berlin', 'reference_text':'Paris is the capital of France.'},timeout=240)
        if r.status_code!=429:break
        time.sleep(20)
    r.raise_for_status()
    if r.headers.get('X-Reviewer')!=target or r.headers.get('X-Review-Mode')!='second' or r.json()['verdict'] not in ('misleading','fabricated'):
        raise ValueError('unexpected reviewer or verdict')
    update('Installed. Independent reviewer confirmed on live incorrect-answer check.')
except Exception as exc:
    update('Installed. Live check incomplete: '+str(exc)[:160])
