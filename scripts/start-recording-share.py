#!/usr/bin/env python3
"""Start the build server + guarded team gateway + temporary HTTPS tunnel. Ctrl+C closes owned children."""
import argparse,http.client,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LOCAL=ROOT/'.local/share'
def health(port,token=None):
 conn=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
 try:
  conn.request('GET','/api/health',headers={'Cookie':'labfit_team='+token} if token else {})
  response=conn.getresponse();return response.status==200 and json.loads(response.read()).get('status')=='ok'
 except (OSError,ValueError):return False
 finally:conn.close()
def main():
 argparse.ArgumentParser(description=__doc__).parse_args()
 LOCAL.mkdir(parents=True,exist_ok=True);children=[]
 try:
  if not (ROOT/'dist/index.html').exists():subprocess.run(['npm','run','build'],cwd=ROOT,check=True)
  subprocess.run([sys.executable,'scripts/db.py','start'],cwd=ROOT,check=True)
  if not health(8000):children.append(subprocess.Popen([sys.executable,'scripts/server.py','--port','8000'],cwd=ROOT))
  # Wait for owned API startup without blocking user feedback for long.
  import time
  for _ in range(50):
   if health(8000):break
   time.sleep(.1)
  else:raise RuntimeError('API startup failed')
  token_file=LOCAL/'access-token';token=token_file.read_text().strip() if token_file.exists() else None
  if not token or not health(8001,token):children.append(subprocess.Popen([sys.executable,'scripts/share-recording.py'],cwd=ROOT))
  for _ in range(100):
   token=token_file.read_text().strip() if token_file.exists() else None
   if token and health(8001,token):break
   time.sleep(.1)
  else:raise RuntimeError('Recording gateway startup failed')
  command=['ssh','-T','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','IdentityFile=none','-o','IdentityAgent=none','-o','StrictHostKeyChecking=accept-new','-o','UserKnownHostsFile='+str(LOCAL/'known_hosts'),'-o','ServerAliveInterval=30','-o','ServerAliveCountMax=3','-o','ExitOnForwardFailure=yes','-o','ConnectTimeout=15','-R','80:127.0.0.1:8001','nokey@localhost.run']
  if (LOCAL/'cloudflared').is_file():command=[str(LOCAL/'cloudflared'),'tunnel','--no-autoupdate','--protocol','http2','--url','http://127.0.0.1:8001']
  tunnel=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);children.append(tunnel)
  print('Creating a temporary HTTPS recording link…',flush=True)
  domain=None
  with (LOCAL/'ssh-tunnel.log').open('w') as log:
   for line in tunnel.stdout:
    log.write(line);log.flush()
    match=re.search(r'https://[a-z0-9-]+\.(?:trycloudflare\.com|(?:app\.)?lhr\.life)',line)
    if match and match[0]!=domain:
     domain=match[0];info={'base_url':domain,'recording_url':domain+'/?access='+token+'&case=sds','rag_recording_url':domain+'/?access='+token+'&case=rag','provider':'cloudflare' if 'trycloudflare.com' in domain else 'localhost.run','local_gateway':8001}
     path=LOCAL/'share-info.json';path.write_text(json.dumps(info,ensure_ascii=False,indent=2));path.chmod(0o600)
     print('\nSDS recording: '+info['recording_url']+'\nRAG recording: '+info['rag_recording_url']+'\nKeep this terminal and Mac running. Ctrl+C closes the tunnel.\n',flush=True)
  code=tunnel.wait()
  if code:raise RuntimeError('Tunnel closed; see .local/share/ssh-tunnel.log')
 except KeyboardInterrupt:pass
 finally:
  for process in reversed(children):
   if process.poll() is None:process.terminate()
  for process in reversed(children):
   try:process.wait(timeout=5)
   except subprocess.TimeoutExpired:process.kill()
if __name__=='__main__':main()
