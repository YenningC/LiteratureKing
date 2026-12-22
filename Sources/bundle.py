from pathlib import Path
import os,sys,shutil,subprocess,json,secrets
root=Path(sys.executable).parent
def create_catalog(c):
  c.executescript("""create table if not exists editions(published text primary key,edition integer,year integer,source text,sha text);
  create table if not exists journals(jid integer primary key,title text,serial text,impact text,subjects text);
  create table if not exists lookup(published text,token text,jid integer);
  create index if not exists idx_lookup on lookup(published,token);""")
def seed():
 import library as L
 L.init()
 import sqlite3
 with sqlite3.connect(root/'Database/journal-editions.sqlite3') as c:
  create_catalog(c)
 with L.db() as c:
  if c.execute('select count(*) from papers').fetchone()[0]:raise RuntimeError('已有资料，停止导入')
 with (root/'Database/answer.key').open('xb') as f:f.write(secrets.token_bytes(32))
 p=root/'Example'
 if not p.exists():return
 import pymupdf
 raw=(p/'article.pdf').read_bytes()
 i=L.put(dict(title='Ten Simple Rules for Writing a Literature Review',authors='Marco Pautasso',journal='PLOS Computational Biology',year='2013',doi='10.1371/journal.pcbi.1003149',tags='文献综述, 阅读方法',extra={'volume':'9','issue':'7','pages':'e1003149','个人标签':'示例, 精读'},manual_reason='软件示例，练习摘录、批注与幻灯片笔记'),'示例项目/综述写作',raw)['id']
 with pymupdf.open(stream=raw,filetype='pdf') as d:
  page=d[0];b=page.search_for('Ten Simple Rules')[0]
  rect=[[100*b.x0/page.rect.width,100*b.y0/page.rect.height,100*b.width/page.rect.width,100*b.height/page.rect.height]]
 sid=secrets.token_hex(16)
 for ext in ['.pptx','.png']:shutil.copyfile(p/('note'+ext),root/'Attachments'/(sid+ext))
 with L.db() as c:
  c.execute('insert into slides values(?,?)',(sid,i))
  c.execute('insert into marks(pid,page,rect,color,comment) values(?,?,?,?,?)',(i,1,L.enc(rect),0,'阅读目标：把综述写作建议转化为下一次检索的行动清单。'))
  c.execute('update papers set note=? where id=?',('示例笔记｜写综述时怎么留下可追溯的证据？\n\n第 1 页 · 先限定问题和读者。每轮检索都写下关键词、日期和取舍理由。\n\n我的做法：每篇记下核心结论、证据和局限，再按问题比较不同论文。\n\n练习：在原文选中一句话，点“摘录”。下方的单页幻灯片也可双击编辑。',i))
 L.index(i)
 import suite240
 suite240.index_extras()
 with L.db() as c:c.execute("update papers set zh_title='撰写文献综述的十条简单规则',zh_source='示例译名' where id=?",(i,))
def install():
 import tempfile,version_backup
 print('我是文献大王 '+version_backup.VERSION+'  |  Windows x64')
 print('升级前请退出旧软件、Codex 和 PPT 编辑器。旧版全局接入请先在旧目录用 Codex.cmd 选择 2 移除。')
 base=Path(os.environ['LOCALAPPDATA'])/'LiteratureKing'
 mode=input('1 全新安装，2 从旧安装升级，其他键退出：').strip()
 if mode not in ('1','2'):return
 old=None
 if mode=='2':
  value=input(f'旧安装目录 [{base}]：').strip().strip('"')
  old=Path(value or base).resolve()
  if not (old/'Database/library.sqlite3').is_file():raise ValueError('所选目录没有旧库，未安装')
  base=old.with_name(old.name+'-'+version_backup.VERSION)
 dest=Path(input(f'新安装目录 [{base}]：').strip().strip('"') or base)
 if any(x in str(dest) for x in '%!$&^'+chr(96)):raise ValueError('请使用不含特殊命令字符的目录')
 if not dest.is_absolute() or dest.exists() or dest.resolve().is_relative_to(root.resolve()) or (old and dest.resolve().is_relative_to(old)):
  raise ValueError('请使用旧目录和解压目录以外、尚不存在的本地 NTFS 目录')
 demo=not old and input('包含一篇示例与 PPT 笔记？[Y/n] ').strip().lower()!='n'
 dest.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.lk-install-') as tmp:
  stage=Path(tmp)/'new'
  stage.mkdir()
  for name in ['我是文献大王.exe','KingTools.exe','Codex.cmd','使用说明.pdf','NOTICE.txt','PRIVACY.md','upgrade.md','codex.md']:
   shutil.copy2(root/name,stage/name)
  for name in ['_runtime','Sources','tools']+(['Example'] if demo else []):shutil.copytree(root/name,stage/name)
  if old:
   print('正在备份和验证旧库，请勿修改文件。')
   snapshot=version_backup.import_install(old,stage)
  subprocess.run([str(stage/'KingTools.exe'),'--finish-upgrade' if old else '--seed'],check=True)
  if dest.exists():raise FileExistsError(dest)
  stage.rename(dest)
 print('安装完成。打开 '+str(dest/'我是文献大王.exe'))
 if old:print('升级前完整快照：',dest/'Backups'/snapshot,'。旧安装保留在',old)
 if '--no-shortcut' not in sys.argv:
  import win32com.client
  sh=win32com.client.Dispatch('WScript.Shell')
  shortcut=Path(sh.SpecialFolders('Desktop'))/('我是文献大王'+(' '+version_backup.VERSION if old else '')+'.lnk')
  if not shortcut.exists():
   l=sh.CreateShortcut(str(shortcut));l.TargetPath=str(dest/'我是文献大王.exe');l.WorkingDirectory=str(dest);l.Save()
def configure():
 import private_mcp
 access=root/'Database/mcp-access.json'
 if not (root/'Database/answer.key').is_file():raise ValueError('请从安装后的目录运行 Codex.cmd')
 print('1 授权一个文献项目，2 撤销本机授权，其他键退出。不会安装全局钩子。')
 op=input('请选择：').strip()
 if op=='2':
  access.unlink(missing_ok=True)
  print('已撤销。请同时移除之前手动添加的项目 MCP 配置并重启 Codex。')
  return
 if op!='1':return
 with private_mcp.connect() as c:
  names=[n for n, in c.execute('select name from projects order by name')]
 for i,n in enumerate(names,1):print(i,n)
 if not names:raise ValueError('请先在文献库内创建项目')
 choice=int(input('输入授权项目编号（更换授权前请移除旧工作区的 MCP 配置）：'))
 if not 1<=choice<=len(names):raise ValueError('无效项目')
 data=dict(project=names[choice-1],pages=input('允许将指定单页 PDF 正文返回模型？[y/N] ').lower()=='y',
           record=input('允许为库中已存在的文献记录引用次数？[y/N] ').lower()=='y')
 data['binding']=secrets.token_hex(16)
 tmp=access.with_suffix('.'+data['binding']+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
 tmp.replace(access)
 print('仅在受信任的本地工作区 .codex/config.toml 添加以下内容，不要提交此配置。重新授权后旧配置失效。')
 print('[mcp_servers.literature_king]')
 print('command = '+json.dumps(sys.executable if sys.platform=='darwin' else str(root/'KingTools.exe'),ensure_ascii=False))
 print('args = ["--mcp", "'+data['binding']+'"]')
 print('default_tools_approval_mode = "prompt"')
def run():
 arg=sys.argv[1] if len(sys.argv)>1 else ''
 if arg=='--install':install()
 elif arg=='--seed':seed()
 elif arg=='--finish-upgrade':
  import library
  if not library.DB.is_file() or (root/'Database/app-version.txt').exists():raise ValueError('未找到待迁移的副本')
  library.init(staged=True)
 elif arg=='--config':configure()
 elif arg=='--hook':return
 elif arg=='--mcp':
  import private_mcp
  for f in [sys.stdin,sys.stdout,sys.stderr]:
   if f is not None:f.reconfigure(encoding='utf8')
  private_mcp.serve()
 elif arg=='--audit':
  import runpy
  for f in [sys.stdin,sys.stdout,sys.stderr]:
   if f is not None:f.reconfigure(encoding='utf8')
  runpy.run_module('king_state',run_name='__main__')
 else:print('请从安装目录运行 Codex.cmd')
