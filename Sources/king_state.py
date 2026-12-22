from pathlib import Path
from contextlib import closing
import hashlib,hmac,json,re,sqlite3,html,datetime,os
from urllib.parse import unquote
from library import ROOT
DB=ROOT/'Database/library.sqlite3'
HOME=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
KEY=ROOT/'Database/answer.key'
def batch(turn):
    if not turn or not KEY.is_file():return ''
    return hmac.digest(KEY.read_bytes(),turn.encode(),'sha256').hex()[:32]
def event(b):
    return 'final'+hashlib.sha256(b.encode()).hexdigest()
def ro(path):
    return sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=.4)
def ids(s):
    s=unquote(re.sub(r'~~~.*?~~~|' + r'`{3}.*?```',' ',s,flags=re.S)).lower()
    out=set()
    for v in re.findall(r'(?<![a-z0-9.])10\.\d{4,9}/[-a-z0-9_./():;+]+',s):
        v=v.rstrip('.,:;')
        while v.endswith(')') and v.count(')')>v.count('('):v=v[:-1]
        if len(v.split('/',1)[1])>0:out.add(v)
    for pattern,prefix in [(r'(?:(?<![a-z0-9])pmid\s*[:： ]\s*|pubmed\.ncbi\.nlm\.nih\.gov/|europepmc\.org/article/med/)(\d{4,10})\b','pmid:'),
                           (r'(?<![a-z0-9])pmc(\d{3,12})\b','pmc'),
                           (r'(?:arxiv\.org/(?:abs|pdf|html)/|arxiv\s*[:：]\s*|10\.48550/arxiv\.)(\d{4}\.\d{4,5}|[a-z.-]+/\d{7})','arxiv:')]:
        out.update(prefix+x for x in re.findall(pattern,s))
    return {x for x in out if not x.startswith('10.48550/arxiv.')}
def aliases(row):
    pid,doi,extra,file=row
    data={k.lower():str(v) for k,v in json.loads(extra or '{}').items()}
    return ids(' '.join([doi or '', 'pmid: '+data.get('pmid',''),data.get('pmcid',''),'arxiv: '+data.get('arxiv','')]))
def linked(b):
    with closing(ro(DB)) as c:
        return set().union(*(aliases(r) for r in c.execute('select p.id,p.doi,p.extra,p.file from citation_links l join papers p on p.id=l.pid where l.eid=? and p.trash=0',(event(b),))))
def source(path):
    if path.suffix!='.zst':return path.open('rb')
    import sys,io
    sys.path.append(str(Path(__file__).parent/'zlib12'))
    import zstandard
    return io.BufferedReader(zstandard.open(path,'rb'))
def completed(path):
    # Read only explicit completion events, never tool outputs or user prompts.
    with source(path) as f:
        for line in f:
            if b'"task_complete"' not in line or not line.endswith(b'\n'):continue
            try:d=json.loads(line)
            except ValueError:continue
            if d.get('type')!='event_msg':continue
            p=d['payload']
            if p.get('type')=='task_complete' and not p.get('error') and p.get('last_agent_message'):
                yield d['timestamp'],p.get('turn_id',''),p['last_agent_message']
def scan():
    with closing(ro(HOME/'state_5.sqlite')) as c:
        paths={Path(r[0].removeprefix('\\\\?\\')) for r in c.execute("select rollout_path from threads where rollout_path is not null")}
    allowed=[(HOME/d).resolve() for d in ['sessions','archived_sessions']]
    index={}
    with closing(ro(DB)) as c:
        for row in c.execute('select id,doi,extra,file from papers where trash=0'):
            for name in aliases(row):index.setdefault(name,set()).add(row[0])
        events={}
        for eid,pid in c.execute('select eid,pid from citation_links'):
            events.setdefault(eid,set()).add(pid)
    seen=set()
    rows=[]
    skipped=0
    for path in paths:
        if not any(path.resolve().is_relative_to(d) for d in allowed):
            skipped+=1
            continue
        plain=path.with_suffix('') if path.suffix=='.zst' else path
        if not path.is_file():
            path=next((f for f in (plain,plain.with_suffix('.jsonl.zst'),allowed[1]/plain.name,allowed[1]/(plain.name+'.zst')) if f.is_file()),path)
        if not path.name.endswith(('.jsonl','.jsonl.zst')) or not any(path.resolve().is_relative_to(d) for d in allowed) or not path.is_file():
            skipped+=1
            continue
        try:
            for stamp,turn,msg in completed(path):
                key=turn or (stamp,hash(msg))
                if key in seen:continue
                seen.add(key)
                found=ids(msg)
                if not found:continue
                b=batch(turn)
                links=events.get(event(b),set()) if b else set()
                when=datetime.datetime.fromisoformat(stamp).astimezone().strftime('%Y-%m-%d %H:%M:%S')
                for name in sorted(found):
                    pids=index.get(name,set())
                    status='本次关联已核实' if links & pids else ('库中有题录，足迹待核对' if pids else '标识未匹配')
                    rows.append((when,name,status))
        except (OSError,ValueError,ImportError):skipped+=1
    summary=f'索引文件 {len(paths)} · 跳过 {skipped} · 已完成回答 {len(seen)} · 标识出现 {len(rows)} · 未匹配 {sum(r[2]=="标识未匹配" for r in rows)}'
    body=''.join('<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in row)+'</tr>' for row in sorted(rows,reverse=True))
    page="""<!doctype html><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>我是文献大王 · 引用核对</title><style>body{font:16px/1.7 'Microsoft YaHei';margin:5%;background:#f3f7fa;color:#17324e}table{background:white;width:100%;text-align:left;border-collapse:collapse}th,td{padding:10px;border-bottom:1px solid #dde6ef;overflow-wrap:anywhere}th{position:sticky;top:0;background:#164b59;color:white}</style>
    <h1>Codex 引用核对</h1><p>"""+str(datetime.datetime.now())[:19]+' · '+summary+"""</p>
    <p>只读快照。每条回答内同一标识只列一次，一篇文献可能有多个标识。示例、核验、禁止入库的内容也可能命中。旧版足迹无法按新批次核实。未匹配数不代表漏录篇数。</p>
    <table><thead><tr><th>回答时间</th><th>候选标识</th><th>核对结果</th></tr></thead><tbody>"""+body+'</tbody></table>'
    report=ROOT/'引用核对.html'
    tmp=report.with_suffix('.'+str(os.getpid())+'.tmp')
    tmp.write_text(page,encoding='utf-8')
    tmp.replace(report)
    print(summary)

def linked_count(b):
    with closing(ro(DB)) as c:
        return c.execute('select count(*) from citation_links l join papers p on p.id=l.pid where l.eid=? and p.trash=0',(event(b),)).fetchone()[0]

if __name__=='__main__':scan()
