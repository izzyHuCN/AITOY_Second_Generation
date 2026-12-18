from pathlib import Path as P
import sys,re,webbrowser,threading,urllib.request
q=P(__file__).resolve().parent
sys.path.insert(0,str(q.parent/'016/Harness-D/live-20261214/app'))
import server as s
port=18764
url=f'http://127.0.0.1:{port}'
class Local(s.Handler):
 def allowed(self):
  return self.headers.get('Host')==url[7:] and self.headers.get('Origin',url)==url and self.headers.get('Sec-Fetch-Site','none') in ['same-origin','none']
 def do_GET(self):
  if not self.allowed():return self._send(403,{})
  if self.path.startswith('/audio/') and not re.fullmatch(r'/audio/[A-Za-z0-9_-]+',self.path):return self._send(404,{})
  super().do_GET()
 def do_POST(self):
  if not self.allowed() or self.headers.get_content_type()!='application/json':return self._send(403,{})
  super().do_POST()
s.WEB=q/'record.html'
s.Handler=Local
if '--open' in sys.argv:
 try:
  if urllib.request.urlopen(url+'/api/status',timeout=1).status==200:
   webbrowser.open(url);sys.exit()
 except OSError:pass
 threading.Timer(2,lambda:webbrowser.open(url)).start()
sys.argv=[__file__,'--port',str(port)]
s.main()
