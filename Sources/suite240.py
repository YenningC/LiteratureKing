import sys,re,json,sqlite3,subprocess,os,hashlib,datetime,uuid,threading
from contextlib import closing
from pathlib import Path
import library as L
def setup(c):
 cols={r[1] for r in c.execute('pragma table_info(papers)')}
 for k in ['zh_title','zh_source']:
  if k not in cols:c.execute("alter table papers add column "+k+" text not null default ''")
 for sql in [
  "create table if not exists event_names(eid text primary key,name text not null,added text default current_timestamp)",
  "create index if not exists by_event_name on event_names(name,eid)",
  "create table if not exists merges240(alias integer primary key,canonical integer,details text,merged text)",
  "create index if not exists by_pmc240 on papers(upper(json_extract(extra,'$.pmcid')))",
  "create index if not exists pending240 on papers(id) where zh_title='' and zh_source='' and trash=0",
  """create trigger if not exists changed240 after update of title on papers when old.title!=new.title
     begin update papers set zh_title='',zh_source='' where id=new.id;end""",
  "create virtual table if not exists extras240 using fts5(pid unindexed,kind unindexed,asset unindexed,location unindexed,body,tokenize='trigram')",
  "create table if not exists files240(asset text primary key,pid integer,stamp text,status text)",
  "create table if not exists chat_aliases(project text,original text,label text,primary key(project,original))",
  "create view if not exists chats240 as select distinct l.pid,e.project,coalesce(a.label,t.name) name from citation_links l join search_events e using(eid) join event_names t using(eid) join memberships m on m.pid=l.pid and m.name=e.project left join chat_aliases a on a.project=e.project and a.original=t.name"]:
  c.execute(sql)
 # Purge legacy XLSX search rows before the first post-upgrade search or daily backup.
 old="select 'a'||id from attachments where lower(path) like '%.xlsx'"
 c.execute("delete from extras240 where asset in (select asset from files240 where stamp not like 'visible-sheets-v1:%' and asset in ("+old+"))")
 c.execute("delete from files240 where stamp not like 'visible-sheets-v1:%' and asset in ("+old+")")
def chats(c):
 return [list(r) for r in c.execute('select project,name,count(*) from chats240 join papers on id=pid where trash=0 group by project,name order by project,name')]
def engine(mode,data):
 if sys.platform=='darwin':
  from mac_server import command
  cmd=command('--engine',mode)
 else:cmd=[str(L.ROOT/'tools/python/python.exe'),'-X','utf8',str(L.ROOT/'Sources/engine240.py'),mode]
 env={k:v for k,v in os.environ.items() if not k.startswith('_PYI')}
 res=subprocess.run(cmd,input=json.dumps(data),capture_output=True,text=True,encoding='utf8',env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=180 if mode in ('layout','layout_fast') else 70)
 if res.returncode:raise ValueError('本机组件失败 '+mode+' '+str(res.returncode)+' '+res.stderr[-140:])
 return json.loads(res.stdout)
def chinese(t):return bool(re.search('[一-龥]',t))
def translate():
 if sys.platform=='darwin':return False
 with L.db() as c:
  todo=c.execute("select id,title from papers where zh_title='' and zh_source='' and trash=0 order by id limit 32").fetchall()
 if not todo:return False
 answers={}
 for i,t in todo:
  if chinese(t):answers[i]=('','原题中文')
  elif len(t)>1100 or re.match(r'^(?:10\.\d{4,9}/|https?://|PMC\d+$|\d+$)',t,re.I) or t.lower().endswith('.pdf'):answers[i]=('','待补题名')
 work=[(i,t) for i,t in todo if i not in answers]
 if work:
  try:
   for (i,t),v in zip(work,engine('translate',[x[1] for x in work])):
    if chinese(v) and len(v)<min(2500,len(t)*3+32):answers[i]=(v,'本机机译')
  except Exception:pass
 with L.db() as c:
  c.executemany("update papers set zh_title=?,zh_source=? where id=? and title=? and zh_title='' and zh_source=''",[(*answers.get(i,('','待重试')),i,t) for i,t in todo])
 return True
def identity(c,m):
 pmc=str(m.get('extra',{}).get('pmcid') or m.get('pmcid') or '').upper().strip()
 if not re.fullmatch(r'PMC\d+',pmc):return
 hits=c.execute("select * from papers where upper(json_extract(extra,'$.pmcid'))=?",(pmc,)).fetchall()
 if len(hits)==1:
  from phase import key
  r=hits[0]
  if m.get('title') and key(m['title'])!=key(r['title']):raise ValueError('PMCID 与已有题名冲突，请核实')
  return r
def duplicates(c):
 from phase import key
 groups={}
 for r in c.execute("select id,title,year,journal,doi,json_extract(extra,'$.pmcid') pmc,file from papers where trash=0"):
  k=key(r['title'])
  if k:groups.setdefault(k,[]).append(dict(r))
 return [sorted(g,key=lambda d:(bool(d['file']),bool(d['doi']),bool(d['pmc'])),reverse=True) for g in groups.values() if len(g)>1]
def merge(c,a,b):
 import upgrade,richnotes
 from phase import key
 if a==b:raise ValueError('需要两条不同的记录')
 main,old=[c.execute('select * from papers where id=? and trash=0',(i,)).fetchone() for i in (a,b)]
 if not main or not old or key(main['title'])!=key(old['title']) or old['file'] or old['doi']:raise ValueError('仅支持将同名且无 DOI、无原文的副本合入主记录')
 x,y=[json.loads(r['extra']) for r in [main,old]]
 for u,v in [(main['year'],old['year']),(main['journal'],old['journal'])]+[(x.get(k),y.get(k)) for k in ('pmid','pmcid','arxiv')]:
  if u and v and key(u)!=key(v):raise ValueError('题录标识、年份或期刊冲突')
 if not any(x.get(k) and x[k]==y.get(k) for k in ('pmid','pmcid','arxiv')):raise ValueError('缺少共同的唯一标识，保留两条记录')
 if c.execute('select 1 from trail_pre11 where pid=?',(b,)).fetchone():raise ValueError('该副本含早期迁移记录，需单独审核')
 c.execute('insert into merges240 values(?,?,?,?)',(b,a,L.enc(dict(paper=dict(old),links=[dict(t) for t in c.execute('select * from citation_links where pid=?',(b,))],body=richnotes.read(c,b,old['note']))),L.now()))
 for k,v in y.items():
  if k in ('个人标签','自动关键词','keywords'):x[k]=', '.join(dict.fromkeys(upgrade.split(x.get(k))+upgrade.split(v)))
  elif v and not x.get(k):x[k]=v
 c.execute('update papers set extra=?,created=min(created,?),star=max(star,?) where id=?',(L.enc(x),old['created'],old['star'],a))
 for k in ('authors','year','journal','abstract','zh_title','zh_source'):
  if not main[k] and old[k]:c.execute(f'update papers set {k}=? where id=?',(old[k],a))
 if old['note'] and old['note']!=main['note']:
  text='\n\n'.join(filter(None,[main['note'],old['note']]))
  body='<br><br>'.join(filter(None,[richnotes.read(c,r['id'],r['note']) for r in [main,old]]))
  richnotes.save(c,a,text,body);c.execute('update papers set note=? where id=?',(text,a))
 for n, in c.execute('select name from memberships where pid=?',(b,)).fetchall():L.link(c,a,n)
 c.execute('insert or ignore into favlinks select fid,? from favlinks where pid=?',(a,b))
 for l in c.execute('select * from citation_links where pid=?',(b,)).fetchall():
  existing=c.execute('select * from citation_links where pid=? and eid=?',(a,l['eid'])).fetchone()
  if existing:
   reasons='；'.join(dict.fromkeys((existing['reason']+'；'+l['reason']).split('；')))
   c.execute('update citation_links set reason=?,at=min(at,?) where id=?',(reasons,l['at'],existing['id']))
   c.execute('delete from citation_links where id=?',(l['id'],))
  else:c.execute('update citation_links set pid=?,token=? where id=?',(a,l['eid']+':'+str(a),l['id']))
 for table in ['attachments','marks','slides','extras240','files240']:c.execute('update '+table+' set pid=? where pid=?',(a,b))
 for table in ['memberships','identities','ocr_pages','pages']:c.execute('delete from '+table+' where pid=?',(b,))
 c.execute('delete from papers where id=?',(b,))
 upgrade.tidy(c,a);upgrade.identity(c,a)
def extra_text(kind,path):
 if kind=='PPT':
  import similar23
  return [('单页',similar23.slide_data(path)[0])]
 if path.suffix.lower()=='.pdf':
  import pymupdf
  with pymupdf.open(path) as doc:return [('第 '+str(p.number+1)+' 页',p.get_text()) for p in doc]
 if path.suffix.lower() in ('.xlsx','.doc'):return engine(path.suffix.lower()[1:],str(path))
 if path.suffix.lower()=='.docx':
  import richnotes
  return [('正文',richnotes.parse(path.read_bytes())['text'])]
 if path.suffix.lower() in ('.csv','.tsv','.txt','.md'):return [('正文',path.read_text('utf-8-sig',errors='replace'))]
 raise ValueError('暂不支持此格式')
def index_extras():
 import upgrade
 with L.db() as c:
  todo=[(i,'附件','a'+str(k),upgrade.pathof(p)) for i,k,p in c.execute('select pid,id,path from attachments')]
  todo.extend((i,'PPT','s'+s,upgrade.pathof('Attachments/'+s+'.pptx')) for i,s in c.execute('select pid,id from slides'))
  known=dict(c.execute('select asset,stamp from files240'))
 for i,kind,k,p in todo:
  stamp=str(p.stat().st_mtime_ns) if p.is_file() else 'missing'
  if p.suffix.lower()=='.xlsx':stamp='visible-sheets-v1:'+stamp
  if known.pop(k,None)==stamp:continue
  try:
   if p.stat().st_size>128*1024**2:raise ValueError('文件过大')
   data=extra_text(kind,p)
   records=[(i,kind,k,('附件 · '+p.name if kind=='附件' else 'PPT')+' · '+n,t) for n,t in data if t.strip()]
   status='已索引' if records else '无文本'
  except Exception as e:records=[];status=str(e)[:160]
  with L.db() as c:
   c.execute('delete from extras240 where asset=?',(k,))
   c.executemany('insert into extras240 values(?,?,?,?,?)',records)
   c.execute('insert or replace into files240 values(?,?,?,?)',(k,i,stamp,status))
 with L.db() as c:
  for k in known:
   c.execute('delete from extras240 where asset=?',(k,));c.execute('delete from files240 where asset=?',(k,))
def operate(a,x):
 with L.db() as c:
  if a=='duplicates240':return duplicates(c)
  if a=='merge240':
   with closing(sqlite3.connect(L.ROOT/'Backups'/('merge-'+uuid.uuid4().hex+'.sqlite3'))) as dest:c.backup(dest)
   c.execute('begin immediate')
   merge(c,int(x['main']),int(x['other']));return True
  if a=='zh240':
   t=x['value'].strip()
   if len(t)>2500 or t and not chinese(t):raise ValueError('请填写中文译名')
   if not c.execute("update papers set zh_title=?,zh_source=? where id=? and title=? and zh_title=?",(t,'手动校订' if t else '',x['id'],x['title'],x['before'])).rowcount:raise ValueError('题名已改变，请刷新')
   return True
  if a=='retry240':return c.execute("update papers set zh_source='' where zh_source='待重试' and trash=0").rowcount
  raise ValueError('未知操作')
