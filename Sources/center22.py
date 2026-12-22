import library as L
import subprocess,re,html,datetime
def action(x):
 op=x.get('op','summary')
 if op=='audit':
  f=L.ROOT/'引用核对.html'
  if x.get('refresh'):
   import sys
   if sys.platform=='darwin':
    from mac_server import command
    cmd=command('--audit')
   else:cmd=[str(L.ROOT/'KingTools.exe'),'--audit']
   subprocess.run(cmd,check=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if not f.exists():return dict(time='暂无报告',items=[])
  s=f.read_text('utf8')
  rows=re.findall(r'<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td>',s)
  if not rows and '标识出现 0' not in s:raise ValueError('无法识别报告，请重新核对')
  return dict(time=datetime.datetime.fromtimestamp(f.stat().st_mtime).strftime('%Y-%m-%d %H:%M'),items=[[html.unescape(v) for v in row] for row in rows])
 if op!='summary':raise ValueError('未知操作')
 with L.db() as c:
  counts={}
  counts['events']=c.execute('select count(*) from search_events').fetchone()[0]
  counts['links']=c.execute('select count(*) from citation_links').fetchone()[0]
  counts['queue']=c.execute("select count(*) from papers where trash=0 and status in ('待 OCR','待索引','待版面解析')").fetchone()[0]
  counts['recent']=[list(r) for r in c.execute("select e.at,e.project,count(*),sum(p.file!='') from (select eid,at,project from search_events order by at desc limit 8) e join citation_links l using(eid) join papers p on p.id=l.pid where p.trash=0 group by e.eid order by e.at desc")]
 return dict(**counts,task={'running':False})
