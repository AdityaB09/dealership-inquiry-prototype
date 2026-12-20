import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from http.server import ThreadingHTTPServer
from test_workflow import Dealer
from desktop_app import execute

class DesktopSessionTests(unittest.TestCase):
    def test_cancel_confirm_duplicate(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Dealer)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            args=SimpleNamespace(url=f'http://127.0.0.1:{server.server_port}/',first_name='Test',last_name='Lead',email='sample@example.com',phone='2025550199',zip='60601',message='Fixture inquiry',passive=True,probe_modal=True,submit=False,deadline=90,submission_db=root/'test.sqlite3')
            before=Dealer.submissions
            for i,(approve,status,count) in enumerate([(False,'CANCELLED',0),(True,'CONFIRMED',1),(True,'DUPLICATE_BLOCKED',1)]):
                out=root/str(i); out.mkdir()
                def decide(page,result,fields):
                    self.assertTrue(any(v=='Test Lead' or v=='Test' for _,v in fields))
                    self.assertEqual(Dealer.submissions,before+count-(1 if status=='CONFIRMED' else 0))
                    return approve
                result=execute(args,decide,out,headed=False,chromium_path=os.environ.get('CHROMIUM_PATH'))
                self.assertEqual(result['status'],status,result)
                self.assertEqual(Dealer.submissions,before+count)
                self.assertTrue((out/'result.json').exists())
                if status=='CONFIRMED': self.assertTrue((out/'confirmation.png').exists())
