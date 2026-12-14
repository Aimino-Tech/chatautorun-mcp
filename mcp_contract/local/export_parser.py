# Shared official user-selected export parser; no network or credentials.
import hashlib,json,re,zipfile
from pathlib import PurePosixPath
LIMIT = 128 * 1024 * 1024
NAME = re.compile(r"conversations(?:[-_]\d+)?\.json", re.I)
def sha(data): return hashlib.sha256(data).hexdigest()
def string(x): return x if isinstance(x, str) else None
def number(x): return x if type(x) in (int, float) else None
def encode(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

def decode(data):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError("duplicate JSON field")
            result[key]=value
        return result
    return json.loads(data,object_pairs_hook=unique)

def normalize(raw):
    if not isinstance(raw, dict): raise ValueError("invalid conversation")
    cid = string(raw.get("conversation_id")) or string(raw.get("id"))
    if not cid: raise ValueError("missing conversation ID")
    gaps = set()
    mapping = raw.get("mapping")
    if not isinstance(mapping, dict):
        gaps.add("mapping_missing"); mapping = {}
    if not mapping: gaps.add("mapping_empty")
    if len(mapping) > 500000: raise ValueError("node limit")
    nodes = {}
    for nid, n in mapping.items():
        if not isinstance(n, dict): gaps.add("invalid_node"); continue
        children = n.get("children")
        if not isinstance(children, list):
            gaps.add("children_missing"); children = []
        if any(not isinstance(c, str) for c in children): gaps.add("invalid_child")
        node = {"parent": string(n.get("parent")), "children": [c for c in children if isinstance(c, str)], "message": None}
        m = n.get("message")
        if isinstance(m, dict):
            a = m.get("author"); role = string(a.get("role")) if isinstance(a, dict) else None
            if not role: gaps.add("role_missing")
            c = m.get("content"); c = c if isinstance(c, dict) else {}
            parts = c.get("parts"); texts = []; refs = []; complete = True
            if isinstance(parts, list):
                for p in parts:
                    if isinstance(p, str): texts.append(p)
                    elif isinstance(p, dict):
                        ref = {k:p[k] for k in ("content_type","asset_pointer","file_id") if isinstance(p.get(k), str)}
                        if ref: refs.append(ref)
                        if isinstance(p.get("text"), str): texts.append(p["text"])
                        elif not ref: gaps.add("unsupported_part"); complete = False
                    else: gaps.add("unsupported_part"); complete = False
            elif isinstance(c.get("text"), str): texts.append(c["text"])
            else: gaps.add("content_parts_missing"); complete = False
            meta = m.get("metadata"); atts = meta.get("attachments") if isinstance(meta, dict) else None
            if isinstance(atts,list):
                for att in atts:
                    if isinstance(att,dict):
                        ref = {k:att[k] for k in ("id","name","mime_type") if isinstance(att.get(k),str)}
                        if ref: refs.append(ref)
            if refs: gaps.add("attachment_bytes_not_imported")
            node["message"] = {"id":string(m.get("id")), "role":role,"created_at":number(m.get("create_time")),
                "updated_at":number(m.get("update_time")),"recipient":string(m.get("recipient")),
                "content_type":string(c.get("content_type")),"text":"\n".join(texts),"attachment_refs":refs,"content_complete":complete}
        elif m is not None or "message" not in n: gaps.add("message_missing_or_invalid")
        nodes[nid] = node
    for nid,n in nodes.items():
        p = n["parent"]
        if p is not None:
            if p not in nodes: gaps.add("missing_parent")
            elif nid not in nodes[p]["children"]: gaps.add("parent_child_mismatch")
        for ch in n["children"]:
            if ch not in nodes: gaps.add("missing_child")
            elif nodes[ch]["parent"] != nid: gaps.add("parent_child_mismatch")
    visited = set()
    for nid in nodes:
        trail = set(); at = nid
        while at in nodes and at not in visited:
            if at in trail: gaps.add("cycle"); break
            trail.add(at); at = nodes[at]["parent"]
        visited.update(trail)
    current = string(raw.get("current_node")); at = current; path = []; seen = set()
    if not current: gaps.add("current_node_missing")
    while at is not None:
        if at in seen: gaps.add("cycle"); break
        if at not in nodes: gaps.add("current_path_incomplete"); break
        seen.add(at); path.append(at); at = nodes[at]["parent"]
    return {"id":cid,"title":string(raw.get("title")),"created_at":number(raw.get("create_time")),
        "updated_at":number(raw.get("update_time")),"current_node":current,"current_path":path[::-1],
        "nodes":nodes,"gaps":sorted(gaps)}

def files(path):
    if path.stat().st_size > LIMIT*2: raise ValueError("archive limit")
    if path.suffix.lower()==".json":
        if path.stat().st_size>LIMIT: raise ValueError("JSON limit")
        yield path.name,path.read_bytes(); return
    if path.suffix.lower()!=".zip": raise ValueError("select ZIP or JSON")
    with zipfile.ZipFile(path) as z:
        members=[i for i in z.infolist() if not i.is_dir() and NAME.fullmatch(PurePosixPath(i.filename).name)]
        if not members: raise ValueError("no conversation JSON")
        if len({i.filename for i in members})!=len(members): raise ValueError("duplicate archive entry")
        if any(i.flag_bits&1 or i.file_size>LIMIT for i in members) or sum(i.file_size for i in members)>LIMIT*2:
            raise ValueError("encrypted or oversized export")
        for i in members:
            with z.open(i) as f:
                data=f.read(LIMIT+1)
                if len(data)!=i.file_size or len(data)>LIMIT: raise ValueError("bad size")
                yield i.filename,data
