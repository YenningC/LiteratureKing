import os,re,sqlite3,json,hashlib,shutil,datetime,uuid,threading,time,html
from pathlib import Path
from contextlib import contextmanager
import ratings233,subprocess
import suite240,hit242
APP=Path(__file__).resolve().parent
import sys
ROOT=Path(os.environ['LITERATUREKING_HOME']) if sys.platform=='darwin' and os.getenv('LITERATUREKING_HOME') else APP.parent
DB=ROOT/'Database'/'library.sqlite3'
def now():return datetime.datetime.now().isoformat(timespec='seconds')
def enc(x):return json.dumps(x,ensure_ascii=False)
@contextmanager
def db():
 c=sqlite3.connect(DB,timeout=25)
 c.row_factory=sqlite3.Row
 try:
  c.execute('pragma foreign_keys=on')
  with c:yield c
 finally:c.close()
def init(*, staged=False):
 import version_backup
 changed=staged or version_backup.before_init(ROOT)
 for s in ['Database','Library','Projects','Backups','Attachments']:(ROOT/s).mkdir(exist_ok=True)
 with db() as c:
  c.execute('pragma journal_mode=WAL')
  c.executescript("""
  create table if not exists papers(id integer primary key,title text not null,authors text default '',year text default '',journal text default '',doi text default '',abstract text default '',tags text default '',extra text default '{}',file text default '',sha text default '',star integer default 0,note text default '',trash integer default 0,created text,status text default '缺失原文',pages integer default 0);
  create unique index if not exists bydoi on papers(doi) where doi!='';
  create unique index if not exists bysha on papers(sha) where sha!='';
  create index if not exists library_overview on papers(trash,star,(file!=''));
  create index if not exists active on papers(trash,id desc);
  create table if not exists projects(name text primary key);
  create table if not exists memberships(pid integer references papers,name text,primary key(pid,name));
  create index if not exists pm on memberships(name,pid);
  create table if not exists trail(pid integer references papers,at text,question text,purpose text,keywords text,project text,reason text,token text unique);

  create table if not exists marks(id integer primary key,pid integer,page integer,rect text,color text,comment text);
  create table if not exists slides(id text primary key,pid integer);
  create virtual table if not exists pages using fts5(pid unindexed,num unindexed,section unindexed,body,tokenize='trigram');
  """)
 import upgrade
 upgrade.migrate()
 import collections23,activity23
 with db() as c:
  c.execute('begin immediate')
  c.execute('create table if not exists note_styles(pid integer primary key references papers(id) on delete cascade,fingerprint text,body text)')
  collections23.setup(c);activity23.setup(c);ratings233.setup(c);suite240.setup(c);hit242.setup(c)
 if staged:
  version_backup.check_files(ROOT,DB)
 if changed:version_backup.mark(ROOT)
def project(n):
 parts=[s.strip() for s in n.strip().split('/')]
 if not n.strip() or any(not s or s[-1]=='.' or re.search(r'[\\:*?"<>|\x00-\x1f]',s) or re.match(r'^(con|prn|aux|nul|com\d|lpt\d)(\.|$)',s,re.I) for s in parts):raise ValueError('请指定有效项目，用 / 分隔层级')
 return '/'.join(parts)
def folder(n):
 p=(ROOT/'Projects'/project(n)).resolve()
 if not p.is_relative_to((ROOT/'Projects').resolve()):raise ValueError('项目路径异常')
 p.mkdir(parents=True,exist_ok=True)
 return p
def link(c,i,n):
 p=folder(n)
 c.execute('insert or ignore into projects values(?)',(n,))
 c.execute('insert or ignore into memberships values(?,?)',(i,n))
 r=c.execute('select title,file from papers where id=?',(i,)).fetchone()
 if r['file']:
  path=p/(str(i)+'_'+re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',r['title'])[:55]+'.pdf')
  if not path.exists():os.link(ROOT/r['file'],path)
  elif not path.samefile(ROOT/r['file']):raise ValueError('项目链接与原文不符，请检查文件')
def norm(s):
 return re.sub('^(https?://(dx[.])?doi[.]org/|doi: *)','',s.strip().lower()).rstrip('.,;')
def pdfmeta(data,expected='',title=''):
 import pymupdf as fitz
 with fitz.open(stream=data,filetype='pdf') as doc:
  if not doc.page_count or doc.needs_pass:raise ValueError('无法读取加密或空 PDF')
  m=doc.metadata or {};t=doc[0].get_text()
  import upgrade
  doi=upgrade.choose(doc,expected,title)
  return dict(title=(m.get('title') or '').strip(),authors=m.get('author') or '',tags=m.get('keywords') or '',doi=doi,pages=len(doc))
progress={};paused=False
def put(meta,n,data=None,event=None,target=None,new_only=False,on_save=None):
 from phase import auto_tags,similar
 n=project(n);m={k:str(v or '').strip() for k,v in meta.items() if k!='extra'}
 sha='';pages=0
 if target:
  with db() as c:ref=c.execute('select doi,title from papers where id=?',(target,)).fetchone()
  if ref:
   for k in ('doi','title'):
    if not m.get(k):m[k]=ref[k]
 if data:
  sha=hashlib.sha256(data).hexdigest();pm=pdfmeta(data,m.get('doi',''),m.get('title',''));pages=pm.pop('pages')
  for k,v in pm.items():
   if not m.get(k):m[k]=v
  if m.get('doi') and pm.get('doi') and norm(m['doi'])!=pm['doi']:raise ValueError('PDF 首面 DOI 与题录不一致')
 m['tags']=auto_tags(m)
 doi=norm(m.get('doi',''))
 if doi and not re.fullmatch(r'10\.\d{4,9}/\S+',doi):raise ValueError('DOI 格式不正确')
 title=m.get('title') or m.get('filename') or doi
 if not title:raise ValueError('请填写题名或 DOI')
 with db() as c:
  c.execute('begin immediate')
  r=c.execute("select * from papers where (sha=? and sha!='') or (doi=? and doi!='') or id=?",(sha,doi,target)).fetchone()
  if not r and not target:r=suite240.identity(c,meta)
  if event and not r and not target and not doi and not sha:
   r=c.execute("select p.* from papers p join trail t on t.pid=p.id where t.token glob ? and p.title=? and p.authors=? and p.year=?",(event['token']+':*',title,m.get('authors',''),m.get('year',''))).fetchone()
  if not r and not target:
   candidate=similar(c,m)
   if candidate and not (doi and candidate['doi']) and not (sha and candidate['sha']):r=candidate
  if not r and not target and (not doi or not data) and m.get('title') and not m.get('authors') and m.get('year'):
   r=c.execute("select * from papers where authors='' and title=? collate nocase and year=? and (doi='' or ?='') and (sha='' or ?='')",(title,m.get('year',''),doi,sha)).fetchone()
  if new_only and r:raise ValueError('已存在匹配条目 #'+str(r['id'])+'，未写入，请直接选择该文献')
  if target and (not r or r['id']!=target):raise ValueError('目标条目不存在或原文已归入其他条目')
  if r and r['doi'] and doi and r['doi']!=doi:raise ValueError('DOI 冲突，请核对原文')
  if r and r['trash']:raise ValueError('文献在回收站，请先恢复')
  if r and sha and r['sha'] and sha!=r['sha']:raise ValueError('同一 DOI 存在不同版本，未覆盖已有 PDF')
  i=r['id'] if r else c.execute('insert into papers(title,created) values(?,?)',(title,now())).lastrowid
  if r and r['title']==doi and title!=doi:c.execute('update papers set title=? where id=?',(title,i))
  for k in ('authors','journal','year','abstract','tags','doi'):
   v=doi if k=='doi' else m.get(k,'')
   if v:c.execute(f"update papers set {k}=? where id=? and {k}=''",(v,i))
  if m.get('zh_title') and suite240.chinese(m['zh_title']) and len(m['zh_title'])<=2500:
   c.execute("update papers set zh_title=?,zh_source='随题录提供' where id=? and title=? and zh_title=''",(m['zh_title'],i,title))
  extra=json.loads(r['extra']) if r else {}
  for k,v in (meta.get('extra') or {}).items():
   if v and not extra.get(k):extra[k]=v
  if m['tags'] and not extra.get('自动关键词') and not extra.get('个人标签'):extra['自动关键词']=m['tags']
  c.execute('update papers set extra=? where id=?',(enc(extra),i))
  if data and (not r or not r['file'] or not (ROOT/r['file']).exists()):
   f='Library/'+sha+'.pdf'
   dest=ROOT/f
   if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest()!=sha:raise ValueError('已有原件校验异常')
   if not dest.exists():
    part=dest.with_suffix('.part');part.write_bytes(data);part.replace(dest)
   c.execute("update papers set file=?,sha=?,pages=?,status='待索引' where id=?",(f,sha,pages,i))
   for a in c.execute('select name from memberships where pid=?',(i,)).fetchall():link(c,i,a[0])
  link(c,i,n)
  if m.get('manual_reason') and not event:
   extra['手动收录原因']=m['manual_reason']
   c.execute('update papers set extra=? where id=?',(enc(extra),i))
  import upgrade
  upgrade.tidy(c,i);upgrade.identity(c,i)
  ratings233.flush(c,i)
  added=0;association=0
  if event:
   prefix=event['token']+':'
   token=prefix+str(i)
   added=c.execute('insert or ignore into search_events values(?,?,?,?,?,?)',(event['token'],now(),event['question'],event['purpose'],event['keywords'],n)).rowcount
   prev=c.execute('select reason from trail where token=?',(token,)).fetchone()
   reasons=list(dict.fromkeys((prev[0].split('；') if prev else [])+event['reasons']))
   if prev:c.execute('update citation_links set reason=? where token=?',('；'.join(reasons),token))
   else:association=c.execute('insert into citation_links(eid,pid,reason,token,at) values(?,?,?,?,?)',(event['token'],i,'；'.join(reasons),token,now())).rowcount
  if on_save:on_save(c,i)
  has=bool(c.execute('select file from papers where id=?',(i,)).fetchone()[0])
 return dict(id=i,new=not r,pdf=has,trail=added,linked=association)
def stats():
 with db() as c:
  if c.execute('select 1 from journal_pending limit 1').fetchone():
   c.execute('begin immediate')
   ratings233.flush(c)
  return dict(chats=suite240.chats(c),extras=list(c.execute("""select
   (select count(*) from papers where trash=0 and id in (select pid from attachments)),
   (select count(*) from papers where trash=0 and (note!='' or id in (select pid from slides))),
   (select count(distinct t.eid) from trail t join search_events e on t.eid=e.eid join papers p on p.id=t.pid where p.trash=0 and t.purpose!='手动收录')""").fetchone()),counts=list(c.execute("select count(*),coalesce(sum(star>0),0),coalesce(sum(file!=''),0) from papers where trash=0").fetchone()),trash=c.execute('select count(*) from papers where trash').fetchone()[0],projects=dict(c.execute('select p.name,coalesce(m.n,0) from projects p left join (select name,count(*) n from memberships where pid not in (select id from papers where trash=1) group by name) m on m.name=p.name')),queued=c.execute("select count(*) from papers where trash=0 and status in ('待索引','待 OCR','待版面解析')").fetchone()[0])
def search(q='',scope='',field='全部',offset=0,limit=40,sort='题名或摘要优先',advanced=None):
 order={'年份降序':'year desc,id desc','年份升序':'year asc,id desc','题名排序':'title collate nocase,id desc','最早入库':'id asc'}.get(sort,'id desc')
 if not 1<=limit<=100:raise ValueError('分页大小异常')
 q=q.strip();conds=['trash=?'];args=[int(scope=='回收站')]
 if scope.startswith('~'):
  pr,chat=json.loads(scope[1:]);conds.append('id in (select pid from chats240 where project=? and name=?)');args.extend([pr,chat])
 if scope.startswith('@'):conds.append('id in (select pid from favlinks where fid=?)');args.append(int(scope[1:]))
 if scope=='收藏':conds.append('star>0')
 if scope=='缺少原文':conds.append("file=''")
 if scope=='有附件':conds.append("id in (select pid from attachments)")
 if scope=='有笔记':conds.append("(note!='' or id in (select pid from slides))")
 if scope=='原文':conds.append("file!=''")
 if scope.startswith('/'):conds.append('id in (select pid from memberships where name=?)');args.append(scope[1:])
 if scope.startswith('*'):conds.append('star=?');args.append(int(scope[1:]))
 fields=dict(题名='title',中文题名="nullif(zh_title,title)",作者='authors',年份='year',期刊='journal',摘要='abstract',标签='tags',笔记='note',DOI='doi',作者单位="json_extract(extra,'$.affiliation')")
 rules=advanced['rules'] if advanced else ([(field,q)] if q else [])
 if advanced and not 1<=len(rules)<=8:raise ValueError('需要 1 到 8 个条件')
 if any(not t.strip() or (advanced and len(t)>256) for k,t in rules):raise ValueError('关键词为空或过长')
 select='select id,title,zh_title,authors,year,journal,doi,star,tags,status,pages'
 with db() as c:
  if rules:
   # Evaluate each distinct term once per field, even when advanced scopes overlap.
   groups={}
   sections=('引言','方法','结果','讨论','结论')
   for j,(kind,term) in enumerate(rules):
    groups.setdefault(term.strip().lower(),{})[kind]=groups.get(term.strip().lower(),{}).get(kind,0)|(1<<j)
   parts=[];values=[]
   for word,masks in groups.items():
    every=masks.get('全部',0)
    for label,k in fields.items():
     mask=every|masks.get('题名' if label=='中文题名' else label,0)
     if mask:
      parts.append(f"select id pid,{mask} flags,occ({k},?) n,{int(label in ('题名','中文题名','摘要'))} from papers where instr(lower({k}),?)>0")
      values.extend([word,word])
    flag=every|masks.get('对话标签',0)|masks.get('标签',0)
    if flag:
     parts.append(f"select pid,{flag},occ(name,?),0 from chats240 where instr(lower(name),?)")
     values.extend([word,word])
    for kind in ['附件','PPT']:
     flag=every|masks.get(kind,0)
     if flag:
      cond='body match ?' if len(word)>=3 else 'instr(lower(body),?)'
      parts.append(f"select pid,{flag},occ(body,?),0 from extras240 where kind=? and "+cond)
      values.extend([word,kind,'"'+word.replace('"','""')+'"' if len(word)>=3 else word])
    flag=every|masks.get('检索足迹',0)
    if flag:
     parts.append(f"select pid,{flag},occ(question||' '||purpose||' '||keywords||' '||reason,?),0 from trail where purpose<>'手动收录'")
     values.append(word)
    flag=every|masks.get('全文',0)
    if flag or any(k in masks for k in sections):
     case='case section '+''.join(f"when '{k}' then {flag|masks.get(k,0)} " for k in sections)+f'else {flag} end'
     cond='body match ?' if len(word)>=3 else 'instr(lower(body),?)'
     parts.append(f'select pid,{case},occ(body,?),0 from pages where '+cond)
     values.extend([word,'"'+word.replace('"','""')+'"' if len(word)>=3 else word])
   if not parts:return []
   class Flags:
    def __init__(self):self.bits=0
    def step(self,x):self.bits|=x
    def finalize(self):return self.bits
   c.create_aggregate('flags_or',1,Flags)
   c.create_function('occ',2,lambda v,w:str(v or '').lower().count(w),deterministic=True)
   gate='' if advanced and advanced.get('any') else f' having flags_or(flags)={(1<<len(rules))-1}'
   select='with matches(pid,flags,n,preferred) as ('+' union all '.join(parts)+'), ranked as (select pid,sum(n) hits,max(preferred) priority from matches where flags>0 and n>0 group by pid'+gate+') '+select +',hits,priority from papers join ranked on id=pid'
   args=values+args
   if sort=='题名或摘要优先':order='priority desc,hits desc,id desc'
   elif sort=='命中次数降序':order='hits desc,id desc'
  else:select+=' from papers'
  rows=[dict(x) for x in c.execute(select+" where "+' and '.join(conds)+' order by '+order+' limit ? offset ?',args+[min(limit,100),max(0,offset)])]
  if rows and (q or advanced):
   pending={r['id']:r for r in rows}
   def mark(pid,label,value,m):
    a,b=m.span()
    left=re.sub(r'\s+',' ',value[max(0,a-60):a])
    right=re.sub(r'\s+',' ',value[b:b+80])
    pending.pop(pid)['preview']=[label,('…' if a>60 else '')+left,m.group(),right+('…' if b+80<len(value) else '')]
   # Explain the leading group with a matching title or abstract, including OR searches.
   if sort=='题名或摘要优先':
    preferred=[(name,re.compile(re.escape(term.strip()),re.I).search) for name in ('题名','中文题名','摘要') for kind,term in rules if kind in ('全部','题名' if name=='中文题名' else name)]
    for row in rows:
     if not row['priority']:continue
     pid=row['id']
     abstract=None
     for name,find in preferred:
      if name=='摘要' and abstract is None:
       abstract=c.execute('select abstract from papers where id=?',(pid,)).fetchone()[0] or ''
      value=row['title'] if name=='题名' else row['zh_title'] if name=='中文题名' else abstract
      m=find(value)
      if m:
       mark(pid,name,value,m);break
   for kind,raw in rules:
    if not pending:break
    word=raw.strip()
    find=re.compile(re.escape(word),re.I).search
    labels=[k for k in fields if kind in ('全部','题名' if k=='中文题名' else k)]
    if labels:
     sql='select id,'+','.join(fields[k] for k in labels)+' from papers where id=?'
     for pid in list(pending):
      data=c.execute(sql,(pid,)).fetchone()
      for name,v in zip(labels,data[1:]):
       value=str(v or '')
       m=find(value)
       if m:
        if name=='笔记':name+=' · 第 '+str(value.count('\n',0,m.start())+1)+' 行'
        mark(pid,name,value,m);break
    if pending and kind in ('全部','全文','讨论','引言','结果','方法','结论'):
     sql='select pid,num,section,body from pages where pid in ('+','.join('?'*len(pending))+')'
     params=list(pending)
     if len(word)>=3:
      sql+=' and body match ?';params.append('"'+word.replace('"','""')+'"')
     else:
      sql+=' and instr(lower(body),lower(?))';params.append(word)
     if kind not in ('全部','全文'):sql+=' and section=?';params.append(kind)
     for pid,n,section,body in c.execute(sql+' order by cast(num as integer),rowid',params):
      pid=int(pid)
      if pid not in pending:continue
      m=find(body)
      if not m:continue
      row=pending[pid]
      mark(pid,'原文第 '+str(n)+' 页'+(' · '+section if section else ''),body,m)
      row['hit']=[int(n),section,''.join(row['preview'][1:])]
      if not pending:break
    if pending and kind in ('全部','标签','对话标签'):
     for pid in list(pending):
      for t, in c.execute('select name from chats240 where pid=?',(pid,)):
       if m:=find(t):mark(pid,'对话标签',t,m);break
    if pending and kind in ('全部','附件','PPT'):
     sql='select pid,location,body,asset from extras240 where pid in ('+','.join('?'*len(pending))+')'
     params=list(pending)
     if kind!='全部':sql+=' and kind=?';params.append(kind)
     sql+=' and instr(lower(body),lower(?)) order by rowid';params.append(word)
     for pid,loc,t,asset in c.execute(sql,params):
      if pid in pending and (m:=find(t)):
       pending[pid]['asset']=asset;mark(pid,loc,t,m)
    if pending and kind in ('全部','检索足迹'):
     sql="select pid,question,purpose,keywords,reason from trail where purpose!='手动收录' and pid in ("+','.join('?'*len(pending))+") order by at,rowid"
     for t in c.execute(sql,list(pending)):
      if t[0] not in pending:continue
      value=' '.join(x or '' for x in t[1:])
      m=find(value)
      if m:
       pos=m.start()
       for name,x in zip(('原始提问','检索目的','关键词','引用原因'),t[1:]):
        if pos<len(x or ''):break
        pos-=len(x or '')+1
       if pos>=0 and pos+len(word)<=len(x or ''):
        mark(t[0],'检索足迹 · '+name,x,find(x))
       else:mark(t[0],'检索足迹',value,m)
  ratings233.add_to_rows(c,rows)
  return rows
def detail(i):
 with db() as c:
  r=dict(c.execute('select * from papers where id=?',(i,)).fetchone())
  ratings233.add_to_rows(c,[r])
  r['extra']=json.loads(r['extra'])
  r['extra'].update({'历史收录原因':a[0] for a in c.execute("select reason from trail where pid=? and purpose='手动收录'",(i,))})
  r['chats']=[list(t) for t in c.execute('select project,name from chats240 where pid=? order by project,name',(i,))]
  r['projects']=[x[0] for x in c.execute('select name from memberships where pid=?',(i,))]
  r['trail']=[dict(x) for x in c.execute("select at,question,purpose,keywords,project,reason from trail where purpose!='手动收录' and pid=? order by rowid desc",(i,))]
  r['slides']=[x[0] for x in c.execute('select id from slides where pid=?',(i,))]
  r['marks']=[dict(x) for x in c.execute('select * from marks where pid=?',(i,))]
  import upgrade
  r['attachments']=upgrade.files(i);r['ocr']=[dict(a) for a in c.execute('select page,status from ocr_pages where pid=? order by page',(i,))]
  return r
def needs_ocr(page,text):
 compact=re.sub(r'\s+','',text)
 if len(compact)<24 or compact.count('\ufffd')>len(compact)*.10:return True
 if len(compact)>200:return False
 area=max(1,page.rect.get_area())
 return any((page.rect & type(page.rect)(info['bbox'])).get_area()>.68*area for info in page.get_image_info())
def scan_page(page,engine):
 import pymupdf as fitz
 scale=min(1.7,2750/max(1,page.rect.width,page.rect.height))
 pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
 if sys.platform=='darwin' and getattr(sys,'frozen',False):return engine(pix.tobytes('png'))
 parts,_=engine(pix.tobytes('png'))
 lines=[[t,min(x for x,y in box)/pix.width,min(y for x,y in box)/pix.height,max(x for x,y in box)/pix.width,max(y for x,y in box)/pix.height] for box,t,_ in parts or [] if t.strip()]
 return '\n'.join(r[0] for r in lines),lines

def section_name(line):
 if len(line)>90:return None
 h=re.sub(r'^[\d.、\s]+','',line.strip().lower()).rstrip(':：')
 h=re.sub(r'^(?:[一二三四五六七八九十]+[、.．]|[（(][一二三四五六七八九十0-9]+[）)])\s*','',h)
 h={'结果与讨论':'讨论','results and discussion':'讨论','材料和方法':'方法','研究背景':'引言','讨论与结论':'讨论','experimental methods':'方法','patients & methods':'方法','star★methods':'方法'}.get(h,h)
 return next((k for k,v in {'讨论':['讨论','discussion','discussions','general discussion'],'结果':['结果','results'],'引言':['前言','引言','introduction','background'],'方法':['研究方法','材料与方法','对象与方法','资料与方法','研究对象与方法','实验方法','方法','patients and methods','methods and materials','online methods','experimental procedures','star methods','materials & methods','materials and methods','methods','methodology'],'结论':['结论','conclusion','conclusions'],'参考':['参考文献','references','online content','data availability']}.items() if h in v),None)

def page_text(raw,md):
 # Use layout reading order when it retains the original text. Some PDFs
 # contain vector-heavy plots or embedded tables that the converter skips.
 md=re.sub(r'(?m)^#{1,6}\s*|\*{2}|_{2}','',md)
 md=re.sub(r'(?m)^\s*\|[ \-:|]+\|\s*$','',md)
 md=re.sub(r'\[([^\]\n]+)\]\(https?://[^\s]+\)',r'\1',md)
 measure=lambda t:len(re.sub(r'[\s|#*_-]','',t))
 score=measure(raw)
 t=md if max(24,score*.90)<=measure(md)<=max(200,score*1.6) else raw
 if t!=raw:
  original={section_name(line) for line in raw.splitlines()}-{None}
  if original and not original.issubset(section_name(line) for line in t.splitlines()):t=raw
 return re.sub(r'(?<=[一-龥])[ \t]+(?=[一-龥])','',t)

def extract_pages(i,path,layout_rows,saved,scans=None):
 import pymupdf as fitz
 sec='正文';rows=[];engine=None;low=[];boxes={}
 with fitz.open(path) as doc:
  if not doc.page_count or doc.needs_pass:raise ValueError('无法读取加密或空 PDF')
  if layout_rows and len(layout_rows)!=len(doc):raise ValueError('解析页数不一致')
  for page in doc:
   while paused:time.sleep(.4)
   n=page.number+1
   raw=page.get_text()
   t=page_text(raw,layout_rows[n-1] if layout_rows else '')
   scan=needs_ocr(page,raw)
   progress.update(id=i,page=n,total=len(doc),task='自动 OCR' if scan else '建立索引')
   if scan:
    prior=saved.get(n,'')
    error=False
    try:
     if scans is not None and str(n) in scans:recognized=scans[str(n)]
     else:
      if sys.platform=='darwin' and getattr(sys,'frozen',False):
       import mac_files
       engine=mac_files.recognize
      if engine is None:
       from rapidocr_onnxruntime import RapidOCR
       engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
      recognized,boxes[n]=scan_page(page,engine)
    except Exception:
     recognized='';error=True
    recognized=re.sub(r'(?<=[一-龥])[ \t]+(?=[一-龥])','',recognized)
    if prior and len(recognized.strip())<.85*len(prior.strip()):
     t=prior;status='已保留原 OCR'
    elif recognized.strip() and (len(recognized.strip())>=len(t.strip()) or '\ufffd' in raw):
     t=recognized;status='OCR 完成'
    else:status='已保留原文字'
    if error:status='识别失败，需核对'
    elif len(t.strip())<24:status='文字不足，需核对'
    low.append((i,n,status))
   chunk=[]
   for line in t.splitlines():
    new=section_name(line)
    if new:
     if chunk:rows.append((i,page.number+1,sec,' '.join(chunk)))
     sec=new;chunk=[]
    chunk.append(line)
   if chunk:rows.append((i,page.number+1,sec,' '.join(chunk)))
 return rows,low,boxes

def write_index(c,i,sha,rows,low,fallback=False,boxes=None):
 if not c.execute("select 1 from papers where id=? and sha=? and file!='' and trash=0",(i,sha)).fetchone():return False
 if not rows and c.execute("select 1 from pages where pid=? limit 1",(i,)).fetchone():
  raise ValueError('未提取到文字，保留原索引')
 for n,lines in (boxes or {}).items():
  if lines:c.execute('insert or replace into scan_lines242 values(?,?,?)',(i,int(n),enc(lines)))
 c.execute('delete from ocr_pages where pid=?',(i,))
 c.executemany('insert into ocr_pages values(?,?,?)',low)
 c.execute('delete from pages where pid=?',(i,))
 c.executemany('insert into pages values(?,?,?,?)',rows)
 empty=sum('需核对' in s for _,_,s in low)
 status='已索引' if not fallback else '已索引 · 版面解析待重试'
 if empty:status+=f' · {empty} 页待识别'
 c.execute('update papers set status=? where id=?',(status,i))
 return True

def index(i):
 with db() as c:
  r=c.execute("select file,sha,pages from papers where id=? and file!='' and trash=0",(i,)).fetchone()
  if not r:return
  saved={int(n):t for n,t in c.execute("select num,group_concat(body,' ') from pages where pid=? and num in(select page from ocr_pages where pid=? and status in ('OCR 完成','已保留原 OCR')) group by num",(i,i))}
 path=ROOT/r['file']
 progress.update(id=i,page=0,total=r['pages'],task='本机版面解析')
 parts=[]
 for mode in (('layout_fast',) if sys.platform=='darwin' else ('layout','layout_fast')):
  try:
   candidate=suite240.engine(mode,str(path))
   if isinstance(candidate,list) and len(candidate)==r['pages'] and all(isinstance(t,str) for t in candidate):
    parts=candidate;break
  except (OSError,ValueError,TimeoutError,subprocess.SubprocessError):pass
 rows,low,boxes=extract_pages(i,path,parts,saved)
 with db() as c:
  c.execute('begin immediate')
  write_index(c,i,r['sha'],rows,low,not parts,boxes)

def worker():
 from phase import daily
 last='';check_files=0
 while True:
  if last!=now()[:10]:
   try:daily();last=now()[:10]
   except (OSError,sqlite3.Error):pass
  progress.clear()
  if paused:time.sleep(1);continue
  with db() as c:r=c.execute("select id,status from papers where status in ('待索引','待 OCR','待版面解析') and trash=0 order by id limit 1").fetchone()
  try:
   if time.monotonic()>check_files:
    check_files=time.monotonic()+45;suite240.index_extras()
   if suite240.translate() and not r:continue
  except Exception as error:progress.update(error=str(error)[:120])
  if not r:time.sleep(3);continue
  try:index(r[0])
  except Exception as e:
   with db() as c:c.execute('update papers set status=? where id=?',('解析失败 '+str(e)[:100],r[0]))

