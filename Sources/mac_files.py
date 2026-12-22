"""macOS-specific desktop integration. No Office automation or network service."""
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid


def open_file(path, reveal=False):
    subprocess.run(['/usr/bin/open', *(['-R'] if reveal else []), str(path.resolve())], check=True)


def recognize(png):
    helper = Path(sys.executable).with_name('LKVision')
    result = subprocess.run([str(helper)], input=png, stdout=subprocess.PIPE, check=True, timeout=90)
    lines = json.loads(result.stdout)
    return '\n'.join(line[0] for line in lines), lines


def preview(path):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        subprocess.run(['/usr/bin/qlmanage','-t','-s','1100','-o',temp,str(path)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25, check=True)
        image = next(Path(temp).glob('*.png'),None)
        if not image:
            raise ValueError('系统无法生成预览，可直接打开幻灯片')
        image.replace(path.with_suffix('.png'))


def import_slide(pid, raw):
    import library as lib
    import similar23
    if len(raw)>128*1024**2:
        raise ValueError('PPTX 超过 128 MB')
    slide = similar23.slide_data(io.BytesIO(raw))
    if slide[3]!=1:
        raise ValueError('请导入只含一张幻灯片的 PPTX')
    sid = uuid.uuid4().hex
    path = lib.ROOT / 'Attachments' / (sid + '.pptx')
    with lib.db() as c:
        c.execute('begin immediate')
        if not c.execute('select 1 from papers where id=? and trash=0',(pid,)).fetchone():
            raise ValueError('文献不可用')
        for old, in c.execute('select id from slides where pid=?',(pid,)):
            other = path.with_name(old+'.pptx')
            if other.is_file() and similar23.same_slide(slide,similar23.slide_data(other)):
                raise ValueError('已存在相同幻灯片')
        path.write_bytes(raw)
        c.execute('insert into slides values(?,?)',(sid,pid))
    try:
        preview(path)
    except (ValueError,OSError,subprocess.SubprocessError):
        pass  # The PPTX is still available when Quick Look cannot render it.
    return sid


def slide(pid, action, sid):
    import library as lib
    if not re.fullmatch('[a-f0-9]{32}',sid) or sid not in lib.detail(pid)['slides']:
        raise ValueError('幻灯片不存在')
    path=lib.ROOT/'Attachments'/(sid+'.pptx')
    if action == 'edit':
        open_file(path)
    elif action == 'refresh':
        preview(path)
    elif action == 'reveal':
        open_file(path,True)
    else:
        raise ValueError('请导入单页 PPTX 文件')
