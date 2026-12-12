"""Package only the four expected CI builds. Run from repository root."""
import os, pathlib, shutil, subprocess, hashlib, zipfile
from pathlib import Path as P

def package(name):
    system,backend=name.split('-')
    win=system=='Windows'
    src=P('runtimes')/name
    out=P('dist')/('Sero-Bilge-'+name)
    out.mkdir(parents=True)
    suffix='.exe' if win else ''
    server=out/('llama-server'+suffix)
    shutil.copyfile(src/server.name,server)
    server.chmod(0o755)
    if backend=='CUDA':
        for dll in ['cudart64_12.dll','cublas64_12.dll','cublasLt64_12.dll']:
            shutil.copy(src/dll,out/dll)
        for license in P('cuda-notices').glob('*.txt'):
            shutil.copy(license,out)
        assert len(list(out.glob('*.txt')))>=2
    for f in ['LICENSE','NOTICE','TRADEMARK.md','CHANGES.md','launcher/KULLANIM.md','compat/LLAMA-LICENSE','compat/bilge.patch']:
        shutil.copy(f,out)
    shutil.copy(P(subprocess.check_output(['go','env','GOROOT'],text=True).strip())/'LICENSE',out/'GO-LICENSE')
    app=out/('Sero'+suffix)
    subprocess.run(['go','build','-trimpath','-ldflags',f'-s -w -X main.backend={backend}','-o',str(app.absolute()),'.'],cwd='launcher',check=True,env=dict(os.environ,CGO_ENABLED='0',GOARCH='amd64',GOOS=system.lower()))
    if win:
        (out/'Baslat.bat').write_text('@echo off\nchcp 65001 >nul\n"%~dp0Sero.exe"\nif errorlevel 1 pause\n',newline='\r\n')
    else:
        sh=out/'baslat.sh'
        sh.write_text('#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nchmod +x ./Sero ./llama-server\nexec ./Sero\n')
        sh.chmod(0o755)
        subprocess.run([str(server),'--version'],check=True)
        t=subprocess.run(['bash',str(sh)],input='0\n',text=True,capture_output=True)
        assert t.returncode and 'Geçersiz seçim' in t.stderr,t
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for f in sorted(out.iterdir()):z.write(f,arcname=out.name+'/'+f.name)
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None
    with archive.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()+'  '+archive.name+'\n'

if __name__=='__main__':
    hashes=''.join(package(n) for n in ['Linux-CPU','Linux-Vulkan','Windows-Vulkan','Windows-CUDA'])
    P('dist/SHA256SUMS').write_text(hashes)
    print(hashes)
