"""Real host processes; no Chrome session or owner configuration is modified."""
import contextlib, io, json, os, queue, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
from mcp_contract.local.identity import AIMINO_BUILD_IDS, EXTENSION_ID, origin_for, configured_origins
from mcp_contract.local.install import install, HOST
from mcp_contract.local.portable import config, exchange, write_private
from mcp_contract.local.diagnose import diagnose
from mcp_contract.test_portable import read_frame, write_frame

class MultiIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.runtime=self.root/'runtime'; self.reg=self.root/'native-host'
        self.launcher=self.root/'native'; self.launcher.write_text('fixture')
    def install(self, **kw):
        with contextlib.redirect_stdout(io.StringIO()), patch('mcp_contract.local.install.register'):
            install(runtime=self.runtime, config_dir=self.reg, launcher=self.launcher, **kw)
    def start(self, origin):
        p=subprocess.Popen([sys.executable,'-m','mcp_contract.local.portable_host','--runtime',str(self.runtime),origin],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        q=queue.Queue()
        def read():
            try:
                while True:q.put(read_frame(p.stdout))
            except (EOFError,OSError):pass
        t=threading.Thread(target=read,daemon=True);t.start()
        def cleanup():
            if p.poll() is None:p.kill();p.wait(timeout=5)
            for f in (p.stdin,p.stdout,p.stderr):f.close()
            t.join(timeout=2)
        self.addCleanup(cleanup)
        return p,q
    def ready(self,p,q):
        self.assertEqual(q.get(timeout=8)['type'],'hello');write_frame(p.stdin,{'type':'ready'})
        ep=self.runtime/'endpoint.json'; end=time.monotonic()+8
        while not ep.exists() and time.monotonic()<end:time.sleep(.02)
        self.assertTrue(ep.exists());return ep
    def test_exact_allowlist_and_diagnostics(self):
        self.install(allow_aimino_builds=True)
        c,k=config(self.runtime); expected={origin_for(i) for i in AIMINO_BUILD_IDS}
        self.assertEqual(set(configured_origins(c)),expected)
        m=json.loads((self.runtime/(HOST+'.json')).read_text());self.assertEqual(set(m['allowed_origins']),expected)
        result=diagnose(self.runtime,'local-owner');self.assertEqual(set(result['allowed_extension_ids']),set(AIMINO_BUILD_IDS));self.assertTrue(result['manifest_origin_matches']);self.assertNotIn(k.hex(),json.dumps(result))
        with self.assertRaises(ValueError):self.install(extension_id='a'*32,allow_aimino_builds=True,allow_custom_extension_id=True,replace=True)
    def test_migration_requires_replace_and_rotates_key(self):
        self.install(extension_id=AIMINO_BUILD_IDS[2],allow_custom_extension_id=True)
        old=config(self.runtime)[1]
        with self.assertRaises(FileExistsError):self.install(allow_aimino_builds=True)
        self.install(allow_aimino_builds=True,replace=True)
        self.assertNotEqual(config(self.runtime)[1],old)
        self.install(allow_aimino_builds=True)
        self.assertEqual(len(configured_origins(config(self.runtime)[0])),3)
    def test_invalid_multi_origin_configs_fail_closed(self):
        self.install(allow_aimino_builds=True); c,_=config(self.runtime)
        for origins in [['*'],[origin_for(EXTENSION_ID),origin_for('a'*32)],[origin_for(EXTENSION_ID)]*3, [origin_for(AIMINO_BUILD_IDS[1])]]:
            bad=dict(c,allowed_origins=origins);write_private(self.runtime/'config.json',json.dumps(bad).encode())
            with self.assertRaises(ValueError):config(self.runtime)
    def test_each_known_origin_real_roundtrip_and_no_concurrent_session(self):
        self.install(allow_aimino_builds=True)
        for i in AIMINO_BUILD_IDS:
            p,q=self.start(origin_for(i));ep=self.ready(p,q); before=ep.read_bytes()
            other=next(j for j in AIMINO_BUILD_IDS if j!=i)
            p2,q2=self.start(origin_for(other));self.assertNotEqual(p2.wait(timeout=8),0);self.assertEqual(ep.read_bytes(),before);self.assertTrue(q2.empty())
            with self.assertRaises(OSError):self.install(allow_aimino_builds=True,replace=True)
            replies=queue.Queue()
            def call():
                try:replies.put(exchange(self.runtime,'local-owner',{'op':'status'}))
                except Exception as e:replies.put(e)
            t=threading.Thread(target=call);t.start();cmd=q.get(timeout=8);self.assertEqual(cmd['command'],{'op':'status'});write_frame(p.stdin,{'id':cmd['id'],'result':{'ok':True,'status':'idle'}});t.join(timeout=9);self.assertEqual(replies.get(timeout=1),{'ok':True,'status':'idle'})
            p.stdin.close();self.assertEqual(p.wait(timeout=8),0);self.assertFalse(ep.exists())
        unauthorized,_=self.start(origin_for('a'*32));self.assertNotEqual(unauthorized.wait(timeout=8),0);self.assertFalse((self.runtime/'endpoint.json').exists())

if __name__=='__main__':unittest.main()
