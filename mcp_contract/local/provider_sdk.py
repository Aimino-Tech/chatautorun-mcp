"""Typed boundary for explicitly authorized provider implementations; no live source bundled."""
from dataclasses import dataclass
from typing import Protocol
from mcp_contract.adapter import Binding, ProviderResult, valid_binding, ident, valid_text

@dataclass(frozen=True)
class ResponseRequest:
    actor: str
    binding: Binding
    user_message_id: str

class AuthorizedResponseSource(Protocol):
    async def read(self, request: ResponseRequest) -> ProviderResult: ...

class ResponseProvider:
    def __init__(self, source: AuthorizedResponseSource | None = None):
        self._source=source

    async def result(self, actor, binding, user_message_id):
        if self._source is None:return ProviderResult("not_available")
        if not ident(actor) or not valid_binding(binding) or not ident(user_message_id):
            return ProviderResult("denied")
        r=await self._source.read(ResponseRequest(actor,binding,user_message_id))
        if not isinstance(r,ProviderResult):return ProviderResult("ambiguous")
        if r.status in ("pending","not_available","denied","ambiguous"):return ProviderResult(r.status)
        if (r.status!="completed" or r.final is not True or r.binding!=binding or
            r.conversation_id!=binding.conversation_id or r.user_message_id!=user_message_id or
            not ident(r.assistant_message_id) or r.assistant_message_id==user_message_id or
            r.source not in ("provider_api", "extension_dom") or
            type(r.verified_provider_response) is not bool or
            (r.source=="provider_api" and not r.verified_provider_response) or
            (r.source=="extension_dom" and r.verified_provider_response) or
            not valid_text(r.answer,100000,256000)):
            return ProviderResult("ambiguous")
        return r
