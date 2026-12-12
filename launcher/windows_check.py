import json,os,time,subprocess as sp,urllib.request as http,hashlib
from pathlib import Path
os.chdir('Türkçe Test/Sero-Bilge-Windows-CPU')
sp.run(['.\\llama-server.exe','--version'],check=True)
url='http://127.0.0.1:8181'
with open('run.log','wb') as log:
    p=sp.Popen(['cmd.exe','/d','/c','Baslat.bat'],env=dict(os.environ,SERO_NO_BROWSER='1'),stdin=sp.PIPE,stdout=log,stderr=sp.STDOUT)
    try:
        for _ in range(60):
            if b'[2]:' in Path('run.log').read_bytes():break
            time.sleep(.25)
        assert p.stdin is not None
        p.stdin.write(b'1\r\n');p.stdin.flush()
        for i in range(300):
            time.sleep(3)
            if i==0 or i%20==0:print(Path('run.log').read_bytes()[-280:].decode('utf8','replace'),flush=True)
            if p.poll() is not None:raise RuntimeError(p.returncode)
            try:
                if json.load(http.urlopen(url+'/health',timeout=2))['status']=='ok':break
            except OSError:pass
        else:raise TimeoutError()
        m=next(Path('gguf').glob('*.gguf'));print(m.name)
        with m.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        assert digest in ['f8d369c603d483bc74cdc66c776c0d8663439e956d83a149a6d609e0303d9633','9a3a93a15acaf2b5dc0a2731176ae1b7057538e0e691ac86bed0890226559c74']
        ui=http.urlopen(http.Request(url+'/',headers={'Accept-Encoding':'gzip, deflate, br','Accept':'text/html'}),timeout=10);print('UI',ui.status,len(ui.read()))
        data=json.dumps(dict(messages=[dict(role='user',content='İstanbul hangi ülkededir? Yalnızca ülke adını yaz.')],max_tokens=32)).encode()
        d=json.load(http.urlopen(http.Request(url+'/v1/chat/completions',data,{'Content-Type':'application/json'}),timeout=120));r=d['choices'][0];print(r)
        assert r['finish_reason']=='stop' and r['message']['content'].strip()
        print('CPU PASS')
        assert 'Q4_K_M' in m.name
    finally:
        if p.poll() is None:sp.run(['taskkill','/PID',str(p.pid),'/T','/F'])
        print(Path('run.log').read_bytes()[-450:].decode('utf8','replace'))
