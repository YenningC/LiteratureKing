"""Exercise the real backend with disposable libraries, from source or an app."""
from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib
import json
import os
import select
import subprocess
import sys
import time
import unittest
from urllib.parse import quote, urlsplit
from urllib.request import build_opener, ProxyHandler, Request

REPO = Path(__file__).resolve().parents[1]
APP = os.getenv('LK_TEST_APP')
CMD = [str(Path(APP).resolve()/'Contents/MacOS/KingServer')] if APP else [sys.executable, str(REPO/'Sources/mac_server.py')]
HTTP = build_opener(ProxyHandler({}))


@unittest.skipUnless(sys.platform == 'darwin', 'macOS only')
class MacTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.home = Path(tmp).resolve()/'中文 library'
        self.env = dict(os.environ, LITERATUREKING_HOME=str(self.home), CODEX_HOME=str(Path(tmp)/'empty'))

    @contextlib.contextmanager
    def service(self):
        with subprocess.Popen(CMD+['--serve'],env=self.env,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
            try:
                self.assertTrue(select.select([proc.stdout],[],[],30)[0])
                self.url = proc.stdout.readline().decode().strip()
                self.assertTrue(self.url.startswith('http://127.0.0.1:'))
                self.origin = 'http://'+urlsplit(self.url).netloc
                yield
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    raise
            self.assertEqual(proc.returncode,0)

    def api(self, route, file=None, **data):
        headers = {'Origin':self.origin,'X-King':'1'}
        raw = json.dumps(data).encode()
        if file:
            headers['X-Info'] = quote(raw)
            raw = file.read_bytes()
        req = Request(self.url+route,raw,headers)
        with HTTP.open(req,timeout=40) as response:
            out=json.load(response)
        self.assertNotIn('error',out)
        return out['v']

    def test_library(self):
        with self.service():
            with HTTP.open(self.url, timeout=5) as r:
                self.assertIn(b"const macOS='darwin'",r.read())
            self.assertIn('types',self.api('schema'))
            file=REPO/'Example/article.pdf'
            pid=self.api('upload',file,name='a.pdf', project='Demo')['id']
            with HTTP.open(Request(self.url+'pdf/'+str(pid),headers={'Range':'bytes=0-4'}),timeout=5) as r:
                self.assertEqual(r.read(),b'%PDF-')
            self.assertTrue(self.api('page',id=pid,page=1)['image'])
            for _ in range(60):
                if self.api('search',q='review',field='全文'):break
                time.sleep(.5)
            else:self.fail('no indexed pages')
            doc=self.api('get',id=pid)
            self.api('richSave',id=pid,note='保留',body='保留',revision=doc['revision'])
            self.assertIn('article',self.api('bib').lower())
            self.api('macSlide',REPO/'Example/note.pptx',id=pid)
            self.assertEqual(len(self.api('get',id=pid)['slides']),1)
            self.assertEqual(self.api('verify')['issues'],[])
            backup=Path(self.api('snapshot'))
            self.assertTrue((backup/'manifest.json').exists())
            restored=Path(self.api('restore',name=backup.name))
            self.assertTrue((restored/'Database/library.sqlite3').exists())
        with self.service():
            self.assertEqual(self.api('get',id=pid)['note'],'保留')
        old = self.home.with_name('old')
        self.home.rename(old)
        subprocess.run(CMD+['--import',str(old)],env=self.env,check=True,timeout=40)
        with self.service():
            self.assertEqual(self.api('get',id=pid)['note'],'保留')
            self.assertEqual(len(self.api('snapshots')),1)
            self.assertTrue((old/'Database/library.sqlite3').is_file())

    @unittest.skipUnless(APP, 'requires packaged Apple Vision helper')
    def test_ocr(self):
        import pymupdf
        with pymupdf.open() as doc:
            page=doc.new_page(width=640,height=140)
            page.insert_text((40,75),'Literature research sample',fontsize=38)
            image=page.get_pixmap().tobytes('png')
        result=subprocess.run([str(Path(CMD[0]).with_name('LKVision'))],input=image,
                              stdout=subprocess.PIPE,check=True,timeout=30)
        self.assertIn('research',json.loads(result.stdout)[0][0].lower())

    def test_lock_and_exit(self):
        with self.service():
            other=subprocess.run(CMD+['--serve'],input=b'',env=self.env,capture_output=True,timeout=15)
            self.assertNotEqual(other.returncode,0)
            self.assertEqual(self.api('stats')['counts'][0],0)
            self.api('quit')
        self.assertEqual(self.home.stat().st_mode & 0o077,0)


if __name__ == '__main__':
    unittest.main()
