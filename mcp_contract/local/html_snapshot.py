"""Offline parser for explicitly supplied saved HTML. Never executes HTML or opens URLs."""
from html.parser import HTMLParser
from pathlib import Path
import json
from mcp_contract.adapter import ident, valid_text
MAX_FILE=8*1024*1024
VOID=set("area base br col embed hr img input link meta param source track wbr".split())
SKIP=set("script style template noscript button svg iframe object canvas".split())
BLOCK=set("p div section article h1 h2 h3 h4 h5 h6 pre li ul ol blockquote table tr".split())

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[];self.rows=[];self.active=None;self.body=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        hidden=tag in SKIP or "hidden" in a or a.get("aria-hidden")=="true" or bool(self.stack and self.stack[-1][2])
        if len(self.stack)>512:raise ValueError("nesting limit")
        if tag not in VOID:self.stack.append((tag,a,hidden))
        if hidden:return
        if "data-chatgpt-assistant-response" in a:
            if self.active is not None:raise ValueError("nested response")
            self.active={"depth":len(self.stack),"final":"data-final-response" in a and any(x[1].get("data-talvt-turn-state")=="complete" for x in self.stack),"ids":a.get("data-chatgpt-search-message-ids","").split(),"parts":[],"bodies":0,"identity":[]}
        if self.active is None:return
        if "data-response-body" in a:
            self.active["bodies"]+=1;self.body=len(self.stack)
        if self.body is not None:
            if "data-chatgpt-selection-message-id" in a:
                self.active["identity"].append((a.get("data-chatgpt-selection-conversation-id"),a["data-chatgpt-selection-message-id"]))
            if tag in BLOCK or tag=="br":self.active["parts"].append("\n")
            if tag in ("td","th"):self.active["parts"].append("\t")
    def handle_endtag(self,tag):
        if tag in VOID:return
        idx=next((i for i in range(len(self.stack)-1,-1,-1) if self.stack[i][0]==tag),None)
        if idx is None:return
        depth=idx+1
        if self.active is not None:
            if self.body is not None and depth<=self.body:self.body=None
            elif self.body is not None and tag in BLOCK and not self.stack[idx][2]:self.active["parts"].append("\n")
            if depth<=self.active["depth"]:
                row=self.active;self.active=None;self.body=None
                self.rows.append(row)
                if len(self.rows)>500:raise ValueError("response limit")
        del self.stack[idx:]
    def handle_data(self,text):
        if self.active is not None and self.body is not None and not(self.stack and self.stack[-1][2]):
            self.active["parts"].append(text)

def parse_html(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_FILE:raise ValueError("file limit")
    p=Parser();p.feed(raw.decode("utf-8"));p.close()
    if p.active is not None:raise ValueError("incomplete markup")
    rows=[];seen=set();skipped=0
    for r in p.rows:
        identities=set(r["identity"])
        if not r["final"] or r["bodies"]!=1 or len(identities)!=1:skipped+=1;continue
        conv,mid=next(iter(identities));body="".join(r["parts"]).strip()
        if not ident(conv) or not ident(mid) or mid not in r["ids"] or not valid_text(body,100000,256000):
            skipped+=1;continue
        if (conv,mid) in seen:raise ValueError("duplicate response identity")
        seen.add((conv,mid))
        rows.append({"conversation_id":conv,"message_id":mid,"text":body})
    return {"source":"user_supplied_html","live":False,"complete_history":False,"verified_provider_response":False,"responses":rows,"skipped":skipped}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("file",type=Path);a=p.parse_args()
    with a.file.open("rb") as f:raw=f.read(MAX_FILE+1)
    print(json.dumps(parse_html(raw),ensure_ascii=True))
if __name__=="__main__":main()
