"""模型协议、目录与资源导出；发现阶段不导入供应商 SDK。"""

from aurora_core.bootstrap import KindReceiver
from aurora_core.components import ComponentFactory, bind_by_name

from .contract import ChatCapabilities, ChatChunk, ChatClient, ChatRequest, ChatResponse, ChoiceClient, EmbeddingClient
from .plugins.model._meta import (
    ADAPTERS,
    CHAT_CAPABILITIES,
    CHAT_CHUNK,
    CHAT_CLIENT,
    CHAT_REQUEST,
    CHAT_RESPONSE,
    CHOICE_CLIENT,
    EMBEDDING_CLIENT,
    model_plugin,
)
from .resources import ChatResource, ChoiceResource, EmbeddingResource


def _factory(cls):
    return ComponentFactory.from_methods(
        cls,
        plugs=(cls.prepare, cls.clean),
        resources=lambda instance: {"model": instance},
        bind=bind_by_name,
    )


def plugin():
    return model_plugin(
        targets={
            ADAPTERS: KindReceiver(frozenset({"adapter"})),
            CHAT_CLIENT: ChatClient,
            CHOICE_CLIENT: ChoiceClient,
            EMBEDDING_CLIENT: EmbeddingClient,
            CHAT_REQUEST: ChatRequest,
            CHAT_RESPONSE: ChatResponse,
            CHAT_CHUNK: ChatChunk,
            CHAT_CAPABILITIES: ChatCapabilities,
        },
        components={
            "chat": _factory(ChatResource),
            "choice": _factory(ChoiceResource),
            "embedding": _factory(EmbeddingResource),
        },
    )
