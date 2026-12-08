"""Run the actual native host subprocess on Linux or Windows (no Chrome required)."""
import json,os,queue,socket,struct,subprocess,sys,tempfile,threading,time,unittest
from unittest.mock import patch
from pathlib import Path
from mcp_contract.local.portable import (init_runtime,write_private,exchange,exact,send_frame,
    host_lock,config)
from mcp_contract.local.protocol import checked_request
ORIGIN="chrome-extension://"+"a"*32+"/"

def read_frame(f):
    head=f.read(4)
    if len(head)!=4:raise EOFError()
    return json.loads(f.read(struct.unpack("=I",head)[0]))

def write_frame(f,value):
    b=json.dumps(value).encode()
    f.write(struct.pack("=I",len(b))+b);f.flush()

class PortableTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.runtime=Path(self.temp.name)/"runtime"
        init_runtime(self.runtime)
        self.key=os.urandom(32)
        write_private(self.runtime/"config.json",json.dumps({"actor":"owner","origin":ORIGIN,"key":self.key.hex()}).encode())
    def tearDown(self):self.temp.cleanup()
    def test_private_config_and_exclusive_lock(self):
        self.assertEqual(config(self.runtime)[1],self.key)
        with host_lock(self.runtime):
            with self.assertRaises(OSError):
                with host_lock(self.runtime):pass
    def test_native_host_authentication_and_disconnect(self):
        p=subprocess.Popen([sys.executable,"-m","mcp_contract.local.portable_host","--runtime",str(self.runtime),ORIGIN],
                           stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        native=queue.Queue()
        def read():
            try:
                while True:native.put(read_frame(p.stdout))
            except (EOFError,OSError):pass
        t=threading.Thread(target=read,daemon=True);t.start()
        try:
            self.assertEqual(native.get(timeout=8),{"type":"hello","actor":"owner","features":["user_shared_response"]})
            write_frame(p.stdin,{"type":"ready"})
            end=time.monotonic()+8
            ep=self.runtime/"endpoint.json"
            while not ep.exists() and time.monotonic()<end:time.sleep(.025)
            self.assertTrue(ep.exists())
            port=json.loads(ep.read_text())["port"]
            # Unauthenticated request MUST NOT reach extension.
            with socket.create_connection(("127.0.0.1",port),timeout=2) as s:
                s.sendall(os.urandom(32));exact(s,64);send_frame(s,b"x"*32+b"{}")
                self.assertEqual(s.recv(1),b"")
            self.assertTrue(native.empty())
            with self.assertRaises(PermissionError):exchange(self.runtime,"other",{"op":"status"})
            # Actual authenticated native command and response.
            replies=queue.Queue()
            def call():
                try:replies.put(exchange(self.runtime,"owner",{"op":"status"}))
                except Exception as e:replies.put(e)
            worker=threading.Thread(target=call);worker.start()
            command=native.get(timeout=8)
            self.assertEqual(command["command"],{"op":"status"})
            write_frame(p.stdin,{"id":command["id"],"result":{"ok":True,"status":"idle"}})
            worker.join(timeout=9)
            self.assertEqual(replies.get(timeout=1),{"ok":True,"status":"idle"})
            p.stdin.close()
            self.assertEqual(p.wait(timeout=8),0)
            self.assertFalse(ep.exists())
            with self.assertRaises(OSError):exchange(self.runtime,"owner",{"op":"status"})
        finally:
            if p.poll() is None:p.kill();p.wait(timeout=5)
            for stream in (p.stdin,p.stdout,p.stderr):stream.close()
            t.join(timeout=2)
    def test_diagnose_redacts_key(self):
        from mcp_contract.local.diagnose import diagnose
        result=diagnose(self.runtime,"owner")
        self.assertEqual(result["config"],"ok")
        self.assertFalse(result["endpoint_present"])
        self.assertNotIn(self.key.hex(),json.dumps(result))

    def test_schema(self):
        for command in ({"op":"evaluate"},{"op":"status","extra":1},{"op":"enqueue","request_id":"a","conversation_id":"b","digest":"x","prompt":"x"}):
            with self.assertRaises(ValueError):
                checked_request(json.dumps({"actor":"owner","command":command}),"owner")

    @unittest.skipUnless(sys.platform=="win32","Windows registry test")
    def test_windows_registry_registration(self):
        import winreg as w
        from mcp_contract.local import install
        reg=r"Software"+chr(92)+"SB11-Portable-QA-"+os.urandom(8).hex()
        manifest=self.runtime/"native.json"
        write_private(manifest,b"{}")
        try:
            with patch.object(install,"REG",reg):
                install.register(manifest,None)
                for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
                    with w.OpenKey(w.HKEY_CURRENT_USER,reg,0,w.KEY_READ|view) as key:
                        self.assertEqual(w.QueryValueEx(key,None)[0],str(manifest))
        finally:
            for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
                try:w.DeleteKeyEx(w.HKEY_CURRENT_USER,reg,view,0)
                except FileNotFoundError:pass
