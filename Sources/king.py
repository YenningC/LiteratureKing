from library import *
import secrets,sys,subprocess,webbrowser,base64,traceback
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit
KEY=secrets.token_urlsafe(24)
def open_local(path,reveal=False):
 if sys.platform=='darwin':
  import mac_files
  mac_files.open_file(path,reveal)
 elif reveal:subprocess.Popen(['explorer.exe','/select,',str(path)])
 else:os.startfile(path)
def slide(i,a,s):
 if sys.platform=='darwin':
  import mac_files
  return mac_files.slide(i,a,s)
 import pythoncom,win32com.client
 if a in ('paste','powerpoint'):s=uuid.uuid4().hex
 elif s not in detail(i)['slides']:raise ValueError('幻灯片不存在')
 path=ROOT/'Attachments'/(s+'.pptx')
 if a=='edit':os.startfile(path);return
 if a not in ('paste','powerpoint','copy','refresh'):raise ValueError('未知幻灯片操作')
 pythoncom.CoInitialize()
 doc=None
 try:
  w=win32com.client.Dispatch('PowerPoint.Application' if a=='powerpoint' else 'KWPP.Application')
  if a in ('paste','powerpoint'):
   source=w.ActivePresentation if w.Presentations.Count else None
   doc=w.Presentations.Add(0)
   if source is not None:
    doc.PageSetup.SlideWidth=source.PageSetup.SlideWidth
    doc.PageSetup.SlideHeight=source.PageSetup.SlideHeight
   doc.Slides.Paste()
   if doc.Slides.Count!=1:raise ValueError('请在 WPS 左侧复制一张幻灯片')
   doc.SaveAs(str(path),24)
   import similar23
   content=similar23.slide_data(path)
   with db() as c:
    c.execute('begin immediate')
    for sid, in c.execute('select id from slides where pid=?',(i,)):
     old=ROOT/'Attachments'/(sid+'.pptx')
     if old.exists() and similar23.same_slide(content,similar23.slide_data(old)):
      doc.Saved=-1;doc.Close();doc=None;path.unlink(missing_ok=True)
      return '重复幻灯片，已跳过'
    c.execute('insert into slides values(?,?)',(s,i))
  else:doc=w.Presentations.Open(str(path),-1,0,0)
  if doc.Slides.Count!=1:raise ValueError('仅支持单页幻灯片')
  if a=='copy':doc.Slides.Item(1).Copy()
  doc.Slides.Item(1).Export(str(path.with_suffix('.png')),'PNG',1100,round(1100*doc.PageSetup.SlideHeight/doc.PageSetup.SlideWidth))
 finally:
  if doc is not None:doc.Saved=-1;doc.Close()
  pythoncom.CoUninitialize()
def bib(x):
 import bibtexparser as b
 if 'content' in x:
  result=[]
  for d in b.loads(x['content']).entries:
   try:result.append(put(dict(title=d.get('title'),doi=d.get('doi'),year=d.get('year'),authors=d.get('author'),journal=d.get('journal'),abstract=d.get('abstract'),tags=d.get('keywords'),extra=d),x['project']))
   except Exception as e:result.append({'error':str(e)})
  return dict(total=len(result),new=sum(bool(v.get('new')) for v in result),errors=[v for v in result if 'error' in v])
 out=b.bibdatabase.BibDatabase()
 with db() as c:
  for r in c.execute('select * from papers where trash=0'):
   e=json.loads(r['extra']);e={k:str(v) for k,v in e.items() if re.fullmatch('[a-zA-Z_]+',k)}
   e.update(ENTRYTYPE=e.get('ENTRYTYPE','article'),ID='king'+str(r['id']),title=r['title'],author=r['authors'],journal=r['journal'],year=r['year'],doi=r['doi'],abstract=r['abstract'],keywords=r['tags'])
   out.entries.append({k:v for k,v in e.items() if v})
 return b.dumps(out)
THEME=ROOT/'Database'/'theme-color.txt'
def theme_color():
 try:
  value=THEME.read_text('ascii').strip()
  if re.fullmatch('#[0-9a-fA-F]{6}',value):return value.lower()
 except (OSError,UnicodeError):pass
 return '#2657bf'
def api(a,x):
 if a=='hits242':
  import hit242
  return hit242.hits(x)
 if a=='widths242':
  f=ROOT/'Database/column-widths.json'
  if 'values' in x:
   values={k:v for k,v in x['values'].items() if k in ('projects','directory','occurrences','detail','notes') and type(v)==int and 80<=v<=8000}
   tmp=f.with_suffix('.'+uuid.uuid4().hex+'.tmp')
   tmp.write_text(enc(values),'utf8');tmp.replace(f)
   return values
  if f.is_file():return json.loads(f.read_text('utf8'))
  return {}
 if a=='annual240':
  import annual240
  return annual240.apply(x)
 if a.endswith('240'):return suite240.operate(a,x)
 if a=='theme':
  value=x.get('color','')
  if not re.fullmatch('#[0-9a-fA-F]{6}',value):raise ValueError('颜色格式无效')
  tmp=THEME.with_suffix('.'+uuid.uuid4().hex+'.tmp')
  tmp.write_text(value.lower(),'ascii')
  tmp.replace(THEME)
  return value.lower()
 if a=='center':
  import center22
  return center22.action(x)
 if a=='within':
  term=x['q'].strip()[:256]
  if not term:return []
  with db() as c:
   return [list(v) for v in c.execute('select num,substr(body,max(1,instr(lower(body),lower(?))-40),125) from pages where pid=? and instr(lower(body),lower(?)) group by num order by num limit 100',(term,int(x['id']),term))]

 i=int(x.get('id',0))
 if a=='fav':
  import collections23
  return collections23.action(x)
 if a=='calendar':
  import activity23
  return activity23.stats(x)
 if a=='indexState':
  with db() as c:
   row=c.execute('select status from papers where id=?',(i,)).fetchone()
   return dict(status=row[0] if row else '',ocr=[list(z) for z in c.execute('select page,status from ocr_pages where pid=? order by page',(i,))])
 if a=='quit':
  threading.Thread(target=server.shutdown,daemon=True).start()
  return
 if a in ('move','batch','verify','snapshot','restore','snapshots','jobs','pause','tags'):
  from phase import action
  return action(a,x)
 if a=='stats':return stats()
 if a=='search':return search(**x)
 if a=='history':
  with db() as c:
   result={}
   for row in c.execute("""with items as (
    select t.eid as grp,
     t.rowid as seq,p.title,t.pid,e.at,t.question,t.purpose,t.keywords,t.project,t.reason
    from trail t join search_events e on e.eid=t.eid join papers p on p.id=t.pid where trash=0 and t.purpose!='手动收录'),
    picked as (select grp,max(seq) as last,max(at) as stamp from items group by grp order by stamp desc,last desc limit 100 offset ?)
    select items.* from items join picked using(grp) order by picked.stamp desc,picked.last desc,seq""",(x.get('offset',0),)):
    d=dict(row);g=d.pop('grp');d.pop('seq')
    result.setdefault(g,dict(**d,legacy=g.startswith('old'),papers=[]))['papers'].append(d)
   return list(result.values())
 if a=='attachment':
  import upgrade
  f=next(v for v in upgrade.files(i,True) if v['id']==x['aid'])
  if not f['verified']:raise ValueError('文件缺失或哈希不符')
  p=upgrade.pathof(f['path'])
  open_local(p,p.suffix.lower()!='.pdf')
  return
 if a in ('get','richSave'):
  import richnotes
  return richnotes.get(i) if a=='get' else richnotes.update(x)
 if a in ('outline','thumb'):
  import pymupdf
  with db() as c:
   f=c.execute("select file from papers where id=? and trash=0",(i,)).fetchone()[0]
   path=(ROOT/f).resolve()
   if not path.is_relative_to((ROOT/'Library').resolve()) or path.suffix!='.pdf':raise ValueError('无有效 PDF')
   with pymupdf.open(path) as doc:
    if a=='thumb':
     p=doc[int(x['page'])-1]
     return base64.b64encode(p.get_pixmap(matrix=pymupdf.Matrix(210/max(p.rect.width,p.rect.height),210/max(p.rect.width,p.rect.height))).tobytes('png')).decode()
    toc=[v for v in doc.get_toc() if 1<=v[2]<=len(doc)]
    if toc:return dict(source='PDF 书签',items=toc)
    return dict(source='按已识别章节生成',items=[[1,k,n] for k,n in c.execute("select section,min(num) from pages where pid=? group by section order by min(num)",(i,))])
 if a=='wordApply':
  import batchword
  return batchword.apply(x['items'])
 if a=='schema':
  d=json.loads((APP/'schema.json').read_text('utf8'));return {'labels':d['locales']['zh-CN'],'roles':{t['itemType']:[v['creatorType'] for v in t.get('creatorTypes',[])] for t in d['itemTypes']},'types':{t['itemType']:[v['field'] for v in t['fields']] for t in d['itemTypes'] if t['fields'] and t['itemType']!='attachment'}}
 if a=='folder':
  n=project(x['name']);folder(n)
  with db() as c:c.execute('insert or ignore into projects values(?)',(n,))
  return
 if a=='bib':return bib(x)
 if a=='create':
  return put(x['meta'],x['project'])
 if a=='open':
  f=detail(i)['file']
  if f and re.fullmatch('Library/[0-9a-f]{64}.pdf',f):open_local(ROOT/f)
  return
 if a=='slide':return slide(i,x['action'],x.get('sid'))
 if a=='backup':
  f=ROOT/'Backups'/('library-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
  with db() as c:
   dst=sqlite3.connect(f);c.backup(dst);dst.close()
  return str(f)

 with db() as c:
  if a=='link':link(c,i,project(x['name']))
  elif a=='update':
   for k,v in x['values'].items():
    if k not in ('title','year','journal','authors','abstract','tags','note','extra','star','trash','doi'):raise ValueError('未知字段')
    c.execute('update papers set '+k+'=? where id=?',(enc(v) if k=='extra' else norm(v) if k=='doi' else v,i))
   if set(x['values']) & {'extra','tags','title','year','authors'}:
    import upgrade
    upgrade.tidy(c,i);upgrade.identity(c,i)
   import ratings233
   ratings233.flush(c,i)
  elif a=='mark':c.execute('insert into marks(pid,page,rect,color,comment) values(?,?,?,?,?)',(i,int(x['page']),enc(x['rect']),int(x['color']),x['comment']))
  elif a=='unmark':c.execute('delete from marks where pid=? and id=?',(i,x['mid']))
  elif a=='retry':c.execute("update papers set status='待索引' where id=? and file!=''",(i,))

  else:raise ValueError('无此操作')
def page(i,n,render=True):
 import pymupdf
 with db() as c:r=c.execute('select file from papers where id=?',(i,)).fetchone()
 with pymupdf.open(ROOT/r['file']) as doc:
  p=doc[n-1];w=p.rect.width;h=p.rect.height
  return dict(image=base64.b64encode(p.get_pixmap(matrix=pymupdf.Matrix(1.8,1.8)).tobytes('png')).decode() if render else '',words=[[b.x0/w,b.y0/h,b.width/w,b.height/h,t] for x,y,u,v,t,*_ in p.get_text('words') for b in [pymupdf.Rect(x,y,u,v)*p.rotation_matrix]])
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def send(self,b,typ='application/json'):
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def pdf(self,i):
  with db() as c:r=c.execute('select file from papers where id=? and trash=0',(i,)).fetchone()
  if not r or not r[0]:return self.send_error(404)
  p=(ROOT/r[0]).resolve()
  if not p.is_relative_to((ROOT/'Library').resolve()) or p.suffix.lower()!='.pdf' or not p.is_file():return self.send_error(404)
  size=p.stat().st_size;start=0;end=size-1
  ran=self.headers.get('Range')
  if ran:
   m=re.fullmatch(r'bytes=(\d+)-(\d*)',ran)
   if not m:return self.send_error(416)
   start=int(m[1]);end=min(int(m[2] or end),end)
   if start>end:return self.send_error(416)
  self.send_response(206 if ran else 200)
  if ran:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  self.send_header('Content-Type','application/pdf')
  self.send_header('Cache-Control','no-store')
  self.send_header('Accept-Ranges','bytes')
  self.send_header('Cross-Origin-Resource-Policy','same-origin')
  left=end-start+1
  self.send_header('Content-Length',str(left));self.end_headers()
  try:
   with p.open('rb') as f:
    f.seek(start)
    while left:
     b=f.read(min(left,262144))
     if not b:break
     self.wfile.write(b);left-=len(b)
  except (ConnectionError,BrokenPipeError):pass
 def do_GET(self):
  if self.path=='/favicon.ico':return self.send((APP/'king.ico').read_bytes(),'image/x-icon')
  prefix='/'+KEY+'/'
  if not self.path.startswith(prefix):return self.send_error(404)
  sub=self.path[len(prefix):]
  m=re.fullmatch('pdf/([0-9]{1,15})',sub)
  if m:return self.pdf(int(m[1]))
  from urllib.parse import unquote
  sub=unquote(sub)
  if re.fullmatch(r'pdfjs/(build|cmaps|standard_fonts)/[A-Za-z0-9_.-]+\.(mjs|bcmap|ttf|pfb)',sub):
   f=APP/sub
   if f.is_file():return self.send(f.read_bytes(),'text/javascript' if sub.endswith('.mjs') else 'application/octet-stream')
  if self.path!='/'+KEY+'/':return self.send_error(404)
  self.send((APP/'ui.html').read_bytes().replace(b'__LK_PLATFORM__',sys.platform.encode('ascii'),1).replace(b'__ACCENT_HEX__',theme_color().encode('ascii'),1),'text/html; charset=utf-8')
 def do_POST(self):
  if not self.path.startswith('/'+KEY+'/') or self.headers.get('Origin')!=origin or self.headers.get('X-King')!='1':return self.send_error(403)
  try:
   n=int(self.headers['Content-Length'])
   if n>512*1024**2:raise ValueError('单文件超过 512 MB')
   raw=self.rfile.read(n);a=self.path.split('/')[-1]
   if a=='wordCheck':
    import similar23
    v=similar23.duplicate(**json.loads(raw))
   elif a=='wordRead':
    import richnotes
    v=richnotes.parse(raw)
   elif a=='macSlide' and sys.platform=='darwin':
    import mac_files
    from urllib.parse import unquote
    v=mac_files.import_slide(int(json.loads(unquote(self.headers['X-Info']))['id']),raw)
   elif a=='wordPlan':
    import batchword
    v=batchword.plan(raw)
   elif a in ('inspectDrop','commitDrop'):
    from urllib.parse import unquote
    import drop23
    meta=json.loads(unquote(self.headers['X-Info']))
    v=drop23.inspect(raw,meta['name'],meta['id']) if a=='inspectDrop' else drop23.save(raw,meta)
   elif a=='upload':
    from urllib.parse import unquote
    meta=json.loads(unquote(self.headers['X-Info']))
    v=put({'filename':meta['name'],'manual_reason':meta.get('reason','')},meta['project'],raw,target=meta.get('id'))
   else:
    x=json.loads(raw)
    if a in ('page','words'):v=page(x['id'],x['page'],a=='page')
    elif a=='preview':
     assert x['sid'] in detail(x['id'])['slides']
     path=ROOT/'Attachments'/(x['sid']+'.png')
     v=base64.b64encode(path.read_bytes()).decode() if path.exists() else ''
    else:v=api(a,x)
   self.send(enc({'v':v}).encode())
  except Exception as e:self.send(enc({'error':str(e) or '请求失败'}).encode())
def launch(url):
 import ctypes
 ctypes.windll.kernel32.SetDllDirectoryW(None)
 edge=Path(os.environ.get('ProgramFiles(x86)',''))/'Microsoft/Edge/Application/msedge.exe'
 if edge.exists():subprocess.Popen([str(edge),'--app='+url,'--user-data-dir='+str(ROOT/'WindowProfile'),'--no-first-run'])
 else:webbrowser.open(url)
if __name__=='__main__' and Path(sys.executable).stem.lower()=='kingtools':
 import bundle
 bundle.run()
elif __name__=='__main__' and sys.platform=='darwin':
 raise SystemExit('请使用 LiteratureKing.app 或 Sources/mac_server.py')
elif __name__=='__main__':
 try:
  import pythoncom,win32com.client
  if '--diagnose' in sys.argv:
   from rapidocr_onnxruntime import RapidOCR
   import pymupdf, httpx,bibtexparser
   engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
   (ROOT/'diagnostics.txt').write_text('OCR, COM, PDF, HTTP, BibTeX OK; '+str(len(api('schema',{})['types']))+' types')
   sys.exit()
  init();server=ThreadingHTTPServer(('127.0.0.1',0),Handler);origin='http://127.0.0.1:'+str(server.server_port)
  url=origin+'/'+KEY+'/'
  if '--test' in sys.argv:(ROOT/'Database'/'test.url').write_text(url)
  else:
   import win32event,win32api
   mutex=win32event.CreateMutex(None,False,'Local\\LKShare242'+hashlib.sha256(str(ROOT).encode()).hexdigest()[:16])
   state=ROOT/'Database'/'window.url'
   if win32api.GetLastError()==183:
    url=state.read_text()
    if re.fullmatch(r'http://127\.0\.0\.1:\d+/[\w-]+/',url):launch(url)
    sys.exit()
   state.write_text(url);launch(url)
  threading.Thread(target=worker,daemon=True).start();server.serve_forever()
 except Exception:(ROOT/'startup-error.txt').write_text(traceback.format_exc(),encoding='utf8');raise


