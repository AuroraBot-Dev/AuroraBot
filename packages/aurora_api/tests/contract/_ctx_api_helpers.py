"""ctx API 契约测试共用的状态身份与订阅跟踪宿主。"""

import asyncio
from dataclasses import replace

from aurora_api.protocol import SUBSCRIBE, UNSUBSCRIBE
from aurora_core.bootstrap import bootstrap
from aurora_core.ctx import StateKey, install_context
from aurora_core.ids import Id
from aurora_core.registry import RegistryEntry

PUBLIC = Id("dev.api:state/public")
PRIVATE = Id("dev.api:state/private")


def make_host():
    registry = bootstrap()
    registry.register_many(RegistryEntry(key, "state_key", StateKey(), "test") for key in (PUBLIC, PRIVATE))
    ctx = install_context(registry)
    active = set()
    removed = asyncio.Event()

    def subscribe(callback, **filters):
        handle = ctx.subscribe(callback, **filters)
        active.add(handle)
        return handle

    def unsubscribe(handle):
        result = ctx.unsubscribe(handle)
        active.remove(handle)
        removed.set()
        return result

    registry.replace(replace(registry.get(SUBSCRIBE), target=subscribe))
    registry.replace(replace(registry.get(UNSUBSCRIBE), target=unsubscribe))
    return registry, ctx, active, removed
