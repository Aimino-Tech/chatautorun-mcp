import json,re

LIMIT=128*1024
FIELDS={"status":set(),"list_chats":set(),"list":{"limit"},"lookup":{"request_id"},"get":{"job_id"},"shared_result":{"job_id"},"completion":{"job_id"},
        "response":{"user_message_id"},"complete_response":{"job_id","user_message_id","assistant_message_id","answer_digest"},"cancel":{"job_id"},"set_repeat":{"job_id","repeat_count"},"update_job":{"job_id"},"pause_queue":{"conversation_id"},"resume_queue":{"conversation_id"},"inspect_queue":{"conversation_id"},
        "enqueue":{"conversation_id","request_id","prompt","digest"}}
ID=re.compile(r"[a-zA-Z0-9_.:@|+~-]{1,220}")

def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON field")
        result[key]=value
    return result

def checked_request(raw,actor):
    msg=json.loads(raw,object_pairs_hook=_unique_object)
    if not isinstance(msg,dict) or set(msg)!={"actor","command"} or msg["actor"]!=actor:
        raise ValueError("denied")
    c=msg["command"]
    if not isinstance(c,dict) or not isinstance(c.get("op"),str) or c["op"] not in FIELDS:
        raise ValueError("invalid command")
    required=FIELDS[c["op"]]|{"op"}
    allowed=(required,required|{"expected_binding"})
    if c["op"]=="update_job":allowed=tuple(required|extra for extra in ({"prompt"},{"repeat_count"},{"prompt","repeat_count"}))
    if c["op"]=="status":allowed+= (required|{"conversation_id"},)
    if set(c) not in allowed:
        raise ValueError("invalid fields")
    if c["op"] in ("enqueue","list","shared_result","completion","response","complete_response") and "expected_binding" not in c:
        raise ValueError("binding required")
    if "expected_binding" in c and not isinstance(c["expected_binding"],dict):
        raise ValueError("invalid binding")
    return c
