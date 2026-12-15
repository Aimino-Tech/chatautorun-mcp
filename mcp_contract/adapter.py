"""Four-tool adapter: no server, browser engine, retry worker or job store.

The existing authenticated gateway supplies actor identity. Queue ports must
atomically scope every read/mutation and retain durable request reservations.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import re
import unicodedata
from typing import Protocol

TOOLS = ("get_status", "submit_prompt", "get_result", "cancel_job")
STATES = frozenset(("queued", "sending", "awaiting_result", "completed",
                    "failed", "cancelled", "uncertain", "unknown"))
PROVIDER_STATES = frozenset(("pending", "not_available", "denied", "ambiguous"))
MAX_PROMPT_CHARS = 20_000
MAX_ANSWER_BYTES = 256_000
MAX_ANSWER_CHARS = 100_000
ID_PATTERN = re.compile(r"[a-zA-Z0-9_.:@|+~-]{1,220}", re.ASCII)
DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}", re.ASCII)

@dataclass(frozen=True, slots=True)
class Binding:
    session_id: str
    tab_id: str
    conversation_id: str
    document_id: str

@dataclass(frozen=True, slots=True)
class Job:
    job_id: str
    binding: Binding
    digest: str
    status: str
    user_message_id: str | None = None
    actor: str = ""
    request_id: str = ""
    revision: int = 0
    assistant_message_id: str | None = None
    answer_digest: str | None = None

@dataclass(frozen=True, slots=True)
class RequestLookup:
    # absent = proven absent, pending = durable reservation/unresolved dispatch,
    # found = existing job. No second enqueue for pending.
    state: str
    job: Job | None = None
    digest: str | None = None

@dataclass(frozen=True, slots=True)
class ProviderResult:
    status: str
    conversation_id: str | None = None
    user_message_id: str | None = None
    assistant_message_id: str | None = None
    answer: str | None = None
    binding: Binding | None = None
    final: bool = False
    source: str = "provider_api"
    verified_provider_response: bool = True
    capture_method: str | None = None

class Bridge(Protocol):
    async def status(self, actor: str) -> dict: ...
    async def selected(self, actor: str) -> Binding | None: ...
    async def current(self, actor: str, binding: Binding) -> bool: ...

class Queue(Protocol):
    async def status(self, actor: str, binding: Binding) -> dict: ...
    async def lookup_request(self, actor: str, request_id: str) -> RequestLookup: ...
    async def enqueue_once(self, actor: str, binding: Binding, request_id: str,
                           digest: str, prompt: str) -> Job: ...
    async def get(self, actor: str, job_id: str) -> Job | None: ...
    async def complete_if_current(self, actor: str, expected: Job,
                                  assistant_id: str, answer_digest: str) -> Job | None: ...
    async def cancel_if_unclaimed(self, actor: str, job_id: str) -> str: ...

class Provider(Protocol):
    async def result(self, actor: str, binding: Binding, user_message_id: str) -> ProviderResult: ...

class RequestConflict(Exception):
    """The queue rejected an already reserved ID with a different payload."""

class RouteChanged(Exception):
    """The queue rejected a stale route or document before dispatch."""

def failure(code, status=None):
    return {"ok": False, "error": code, **({"status": status} if status else {})}

def ident(value):
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None

def valid_binding(b):
    return isinstance(b, Binding) and all(ident(v) for v in
        (b.session_id, b.tab_id, b.conversation_id, b.document_id))

def valid_job(job, actor, *, job_id=None, request_id=None):
    return (isinstance(job, Job) and ident(job.job_id) and job.actor == actor
            and ident(job.request_id) and valid_binding(job.binding)
            and isinstance(job.digest, str) and DIGEST_PATTERN.fullmatch(job.digest) is not None
            and type(job.revision) is int and job.revision >= 0
            and (job_id is None or job.job_id == job_id)
            and (request_id is None or job.request_id == request_id))

def status_of(job):
    if job.status == "claimed":
        return "sending"
    if job.status == "sent_confirmed":
        return "awaiting_result" if ident(job.user_message_id) else "uncertain"
    if not isinstance(job.status, str) or job.status not in STATES:
        return "uncertain"
    if job.status == "awaiting_result" and job.user_message_id is not None and not ident(job.user_message_id):
        return "uncertain"
    if job.status == "completed" and not ident(job.user_message_id):
        return "uncertain"
    if job.status == "completed" and (not ident(job.assistant_message_id)
            or job.assistant_message_id == job.user_message_id or not isinstance(job.answer_digest, str)
            or not DIGEST_PATTERN.fullmatch(job.answer_digest)):
        return "uncertain"
    return job.status

def valid_text(value, max_chars, max_bytes):
    if not isinstance(value, str) or len(value) > max_chars or not value.strip():
        return False
    try:
        if len(value.encode("utf-8")) > max_bytes:
            return False
    except UnicodeError:
        return False
    return ("\x00" not in value and any(not c.isspace() and
            unicodedata.category(c) not in ("Cc", "Cf", "Cs") for c in value))

def digest_for(conversation_id, prompt):
    return sha256(json.dumps([conversation_id, prompt], ensure_ascii=False,
                             separators=(",", ":")).encode("utf-8")).hexdigest()

def accepted(job, actor, request_id, digest, conversation_id):
    if not valid_job(job, actor, request_id=request_id):
        return failure("QUEUE_UNAVAILABLE", "uncertain")
    if job.digest != digest or job.binding.conversation_id != conversation_id:
        return failure("REQUEST_ID_CONFLICT")
    return {"ok": True, "job_id": job.job_id, "status": status_of(job)}

def pending_result(status="not_available"):
    return {"ok": True, "status": "uncertain" if status == "ambiguous" else "awaiting_result",
            "provider_status": status}

class Adapter:
    __slots__ = ("bridge", "queue", "provider", "timeout")

    def __init__(self, bridge: Bridge, queue: Queue, provider: Provider, *, timeout=10.0):
        if not isinstance(timeout, (int, float)) or not 0 < timeout <= 90:
            raise ValueError("invalid dependency timeout")
        self.bridge, self.queue, self.provider, self.timeout = bridge, queue, provider, timeout

    async def _bounded(self, operation):
        return await asyncio.wait_for(operation, timeout=self.timeout)

    async def _current(self, actor, binding):
        return valid_binding(binding) and await self._bounded(
            self.bridge.current(actor, binding)) is True

    async def call(self, actor, tool, args):
        if not ident(actor) or not isinstance(tool, str) or tool not in TOOLS or not isinstance(args, dict):
            return failure("INVALID_REQUEST")
        try:
            if tool == "get_status" and not args:
                return await self.get_status(actor)
            if tool == "submit_prompt" and set(args) == {"conversation_id", "prompt", "request_id"}:
                return await self.submit_prompt(actor, **args)
            if tool in ("get_result", "cancel_job") and set(args) == {"job_id"} and ident(args["job_id"]):
                return await getattr(self, tool)(actor, args["job_id"])
            return failure("INVALID_ARGUMENT")
        except Exception:
            # Never stringify raw dependency exceptions or data. Caller cancellation
            # propagates; durable queue reservation survives an interrupted response.
            return failure("DEPENDENCY_UNAVAILABLE", "uncertain" if tool != "get_status" else None)

    async def get_status(self, actor):
        s = await self._bounded(self.bridge.status(actor))
        connected = s.get("connected") is True
        capture_available = connected and s.get("response_capture_available") is True
        base = {"ok": True, "gateway_connected": connected,
                "provider_connected": connected and s.get("provider_connected") is True,
                "response_capture_available": capture_available,
                "response_capture_mode": s.get("response_capture_mode") if capture_available else None,
                "session_id": None, "tab_id": None, "conversation_id": None,
                "extension_version": None, "queue_status": "unknown", "queue_count": None}
        b = await self._bounded(self.bridge.selected(actor)) if connected else None
        if not await self._current(actor, b):
            return base
        q = await self._bounded(self.queue.status(actor, b))
        if not await self._current(actor, b):
            return base
        version = q.get("extension_version")
        count = q.get("count")
        return {**base, "session_id": b.session_id, "tab_id": b.tab_id,
                "conversation_id": b.conversation_id,
                "extension_version": version if isinstance(version, str) and
                re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,3}", version) else None,
                "queue_status": q.get("status") if q.get("status") in
                ("idle", "queued", "paused", "sending", "unknown") else "unknown",
                "can_submit": q.get("can_submit") is True if "can_submit" in q else q.get("status") in ("idle","queued","sending") and type(count) is int and count<100,
                "can_dispatch": q.get("can_dispatch") is True if "can_dispatch" in q else q.get("status") in ("idle","queued","sending"),
                "queue_count": count if type(count) is int and 0 <= count <= 100 else None}

    async def _lookup(self, actor, request_id, digest, conversation_id):
        receipt = await self._bounded(self.queue.lookup_request(actor, request_id))
        if not isinstance(receipt, RequestLookup):
            return failure("LOOKUP_UNCONFIRMED", "uncertain")
        if receipt.state == "found":
            return accepted(receipt.job, actor, request_id, digest, conversation_id)
        if receipt.state == "absent" and receipt.job is None and receipt.digest is None:
            return None
        if (receipt.state == "pending" and receipt.job is None and isinstance(receipt.digest, str)
                and DIGEST_PATTERN.fullmatch(receipt.digest) and receipt.digest != digest):
            return failure("REQUEST_ID_CONFLICT")
        return failure("ENQUEUE_UNCONFIRMED", "uncertain")

    async def submit_prompt(self, actor, conversation_id, prompt, request_id):
        if (not ident(conversation_id) or not ident(request_id) or
                not valid_text(prompt, MAX_PROMPT_CHARS, 4 * MAX_PROMPT_CHARS)):
            return failure("INVALID_ARGUMENT")
        digest = digest_for(conversation_id, prompt)
        previous = await self._lookup(actor, request_id, digest, conversation_id)
        if previous is not None:
            return previous
        select_for=getattr(self.bridge,"selected_for",None)
        binding = await self._bounded(select_for(actor,conversation_id) if select_for else self.bridge.selected(actor))
        if not valid_binding(binding) or binding.conversation_id != conversation_id or not await self._current(actor, binding):
            return failure("ROUTE_UNAVAILABLE")
        try:
            job = await self._bounded(self.queue.enqueue_once(actor, binding, request_id, digest, prompt))
        except RequestConflict:
            return failure("REQUEST_ID_CONFLICT")
        except RouteChanged:
            return failure("ROUTE_UNAVAILABLE")
        except Exception:
            # Never dispatch a second enqueue after a possibly accepted first call.
            result = await self._lookup(actor, request_id, digest, conversation_id)
            return result if result is not None else failure("ENQUEUE_UNCONFIRMED", "uncertain")
        result = accepted(job, actor, request_id, digest, conversation_id)
        if result.get("ok") and job.binding != binding:
            # A concurrent duplicate can legitimately resolve to its original
            # binding; require confirmation by the authoritative request lookup.
            confirmed = await self._lookup(actor, request_id, digest, conversation_id)
            return confirmed if confirmed is not None else failure("ENQUEUE_UNCONFIRMED", "uncertain")
        return result

    async def _read_job(self, actor, job_id):
        job = await self._bounded(self.queue.get(actor, job_id))
        if job is None:
            return None
        if not valid_job(job, actor, job_id=job_id):
            raise ValueError("invalid queue receipt")
        return job

    async def get_result(self, actor, job_id):
        job = await self._read_job(actor, job_id)
        if job is None:
            return {"ok": True, "status": "unknown"}
        status = status_of(job)
        if status not in ("awaiting_result", "completed"):
            return {"ok": True, "status": status}
        if status == "awaiting_result" and not job.user_message_id:
            return pending_result("pending")
        if not await self._current(actor, job.binding):
            return pending_result()
        r = await self._bounded(self.provider.result(actor, job.binding, job.user_message_id))
        # Provider calls may span route switches, edits, cancellation, reloads
        # or concurrent completion. Never release a stale receipt's answer.
        if await self._read_job(actor, job_id) != job or not await self._current(actor, job.binding):
            return pending_result("ambiguous")
        if not isinstance(r, ProviderResult) or not isinstance(r.status, str):
            return pending_result("ambiguous")
        if r.status in PROVIDER_STATES:
            return pending_result(r.status)
        if (r.status != "completed" or r.final is not True or r.binding != job.binding
                or r.conversation_id != job.binding.conversation_id
                or r.user_message_id != job.user_message_id or not ident(r.assistant_message_id)
                or r.assistant_message_id == r.user_message_id
                or r.source not in ("provider_api", "extension_dom")
                or type(r.verified_provider_response) is not bool
                or (r.source == "provider_api" and not r.verified_provider_response)
                or (r.source == "extension_dom" and r.verified_provider_response)
                or not valid_text(r.answer, MAX_ANSWER_CHARS, MAX_ANSWER_BYTES)):
            return pending_result("ambiguous")
        answer_digest = sha256(r.answer.encode("utf-8")).hexdigest()
        if status == "completed":
            if job.assistant_message_id != r.assistant_message_id or job.answer_digest != answer_digest:
                return pending_result("ambiguous")
            completed = job
        else:
            completed = await self._bounded(self.queue.complete_if_current(
                actor, job, r.assistant_message_id, answer_digest))
            if (not valid_job(completed, actor, job_id=job_id, request_id=job.request_id)
                    or completed.revision <= job.revision
                    or completed != replace(job, revision=completed.revision, status="completed",
                                            assistant_message_id=r.assistant_message_id, answer_digest=answer_digest)):
                return pending_result("ambiguous")
        if await self._read_job(actor, job_id) != completed or not await self._current(actor, job.binding):
            return pending_result("ambiguous")
        return {"ok": True, "status": "completed", "conversation_id": r.conversation_id,
                "user_message_id": r.user_message_id, "assistant_message_id": r.assistant_message_id,
                "answer": r.answer, "source": r.source,
                "verified_provider_response": r.verified_provider_response,
                "capture_method": r.capture_method}

    async def cancel_job(self, actor, job_id):
        job = await self._read_job(actor, job_id)
        if job is None:
            return failure("UNKNOWN", "unknown")
        status = status_of(job)
        if status == "cancelled":
            return {"ok": True, "status": "cancelled"}
        if status == "uncertain":
            return failure("UNCERTAIN", "uncertain")
        if status != "queued":
            return failure("TOO_LATE", "too_late")
        # The queue's atomic cancellation, not this snapshot, decides eligibility.
        result = await self._bounded(self.queue.cancel_if_unclaimed(actor, job_id))
        if result == "cancelled":
            receipt = await self._read_job(actor, job_id)
            if (receipt is not None and receipt.binding == job.binding
                    and receipt.request_id == job.request_id and receipt.digest == job.digest
                    and receipt.status == "cancelled" and receipt.revision > job.revision):
                return {"ok": True, "status": "cancelled"}
            return failure("CANCEL_UNCONFIRMED", "uncertain")
        if result in ("too_late", "uncertain", "unknown"):
            return failure(result.upper(), result)
        return failure("CANCEL_UNCONFIRMED", "uncertain")
