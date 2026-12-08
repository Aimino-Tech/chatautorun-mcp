import unittest
from mcp_contract.local.html_snapshot import parse_html
from mcp_contract.local.provider_sdk import ResponseProvider
from mcp_contract.adapter import Binding, ProviderResult

def html(mid="a1",state="complete",body="<p>Answer</p><pre>  code\n    indent</pre><button>Copy</button>"):
    return f'<div data-talvt-turn-state="{state}"><div data-chatgpt-assistant-response data-final-response data-chatgpt-search-message-ids="turn {mid}"><div data-response-body><div data-chatgpt-selection-conversation-id="chat" data-chatgpt-selection-message-id="{mid}">{body}</div></div></div></div>'

class Offline(unittest.TestCase):
    def test_saved_layout(self):
        result=parse_html((html()+html("a2",state="streaming")).encode())
        self.assertEqual(len(result["responses"]),1)
        self.assertEqual(result["skipped"],1)
        text=result["responses"][0]["text"]
        self.assertIn("  code\n    indent",text)
        self.assertNotIn("Copy",text)
        self.assertFalse(result["live"])
    def test_duplicate_fails(self):
        with self.assertRaises(ValueError):parse_html((html()+html()).encode())

class SDK(unittest.IsolatedAsyncioTestCase):
    async def test_disabled(self):
        self.assertEqual((await ResponseProvider().result("owner",Binding("s","t","c","d"),"u")).status,"not_available")
    async def test_wrong_binding(self):
        b=Binding("s","t","c","d")
        class Source:
            async def read(self,request):
                return ProviderResult("completed","other","u","a","answer",b,True)
        self.assertEqual((await ResponseProvider(Source()).result("owner",b,"u")).status,"ambiguous")
