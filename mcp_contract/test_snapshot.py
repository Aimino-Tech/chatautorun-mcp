import json,tempfile,unittest
from pathlib import Path
from dataclasses import replace
from mcp_contract.adapter import Binding,Job,digest_for
from mcp_contract.local.snapshot import load,execute

def fixture():
    def n(parent,children,id=None,role=None,text=None,**extra):
        return {"parent":parent,"children":children,"message":None if id is None else {
            "id":id,"author":{"role":role},"recipient":"all","content":{"content_type":"text","parts":[text]},
            "status":"finished_successfully","end_turn":role=="assistant",**extra}}
    return {"id":"chat-a","current_node":"a","mapping":{
        "root":n(None,["u"]),"u":n("root",["a"],"user-1","user","Question"),
        "a":n("u",[],"assistant-1","assistant","Exact answer")}}
B=Binding("session","tab","chat-a","doc")
J=Job("job",B,digest_for("chat-a","Question"),"awaiting_result","user-1","owner","req",1)
class Bridge:
    def __init__(self):self.b=B;self.active=True
    async def selected(self,_):return self.b
    async def current(self,_,b):return self.active and b==self.b
class Queue:
    def __init__(self):self.job=J
    async def get(self,*_):return self.job
class Adapter:
    def __init__(self):self.bridge=Bridge();self.queue=Queue()

class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.file=Path(self.tmp.name)/"conversations.json"
    def tearDown(self):self.tmp.cleanup()
    def snapshot(self,c=None):
        self.file.write_text(json.dumps([c or fixture(),{"id":"other","title":"other secret"}]),encoding="utf8")
        return load(self.file,"chat-a")
    async def test_exact_response(self):
        s=self.snapshot();r=(await execute(Adapter(),"owner",s,"get_exported_response",{"job_id":"job"})).structuredContent
        self.assertEqual(r["answer"],"Exact answer");self.assertEqual(r["status"],"historical_response");self.assertFalse(r["live"])
    async def test_history_and_route(self):
        s=self.snapshot();a=Adapter()
        r=(await execute(a,"owner",s,"read_conversation",{"conversation_id":"chat-a","limit":20})).structuredContent
        self.assertEqual([x["text"] for x in r["messages"]],["Question","Exact answer"])
        self.assertNotIn("other secret",json.dumps(r))
        a.bridge.active=False
        r=(await execute(a,"owner",s,"read_conversation",{"conversation_id":"chat-a","limit":20})).structuredContent
        self.assertFalse(r["ok"]);self.assertNotIn("messages",r)
    async def test_wrong_actor_receipt_and_digest(self):
        s=self.snapshot();a=Adapter()
        for job in (replace(J,actor="other"),replace(J,user_message_id=None),replace(J,digest="a"*64),replace(J,binding=replace(B,document_id="old"))):
            a.queue.job=job
            r=(await execute(a,"owner",s,"get_exported_response",{"job_id":"job"})).structuredContent
            self.assertFalse(r["ok"]);self.assertNotIn("answer",r)
    def test_regenerated_or_unfinished(self):
        c=fixture();c["mapping"]["u"]["children"].append("b")
        c["mapping"]["b"]=json.loads(json.dumps(c["mapping"]["a"]));c["mapping"]["b"]["message"]["id"]="assistant-2"
        self.assertNotIn("answer",self.snapshot(c).result(J))
        c=fixture();c["mapping"]["a"]["message"]["end_turn"]=False
        self.assertNotIn("answer",self.snapshot(c).result(J))
    def test_hidden_content(self):
        c=fixture();c["mapping"]["a"]["message"]["metadata"]={"is_visually_hidden_from_conversation":True}
        s=self.snapshot(c)
        self.assertNotIn("Exact answer",json.dumps(s.history(20)))
        self.assertNotIn("answer",s.result(J))
    def test_bad_graph_and_duplicate(self):
        c=fixture();c["mapping"]["u"]["parent"]="missing"
        with self.assertRaises(ValueError):self.snapshot(c)
        self.file.write_text(json.dumps([fixture(),fixture()]))
        with self.assertRaises(ValueError):load(self.file,"chat-a")
