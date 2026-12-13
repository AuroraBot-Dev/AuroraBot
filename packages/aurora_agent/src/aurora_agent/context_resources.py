"""默认阶段的可选预算和压缩资源；模型与归档服务由装配借入。"""

from aurora_core import plug
from aurora_core.components import ComponentFactory, bind_by_name

from .compaction import HistoryCompactor
from .input_budget import ModelInputBudget
from .parameters import DEFAULT_COMPACTION_TIMEOUT, DEFAULT_INPUT_CHARS, DEFAULT_SUMMARY_CHARS
from .plugins.defaults._meta import BUDGET_CONFIGURE, COMPACTION_CONFIGURE


class BudgetResource(ModelInputBudget):
    def __init__(self, *, ctx, states, options):
        if "config" in states and options:
            raise ValueError("参数须选择配置状态或显式 options")
        super().__init__(options.get("max_chars", DEFAULT_INPUT_CHARS))
        self.ctx, self.states = ctx, states

    @plug(BUDGET_CONFIGURE)
    def configure(self):
        if "config" in self.states:
            self.max_chars = self.states["config"].get(self.ctx)["max_chars"]


class CompactionResource:
    """装配时导出稳定的压缩入口，预算配置就绪后创建压缩器。"""

    def __init__(self, *, ctx, states, options):
        if "config" in states and options:
            raise ValueError("参数须选择配置状态或显式 options")
        self.ctx, self.states, self.options = ctx, states, options
        self._compactor: HistoryCompactor

    def bind(self, *, chat, budget, recorder=None):
        self.client, self.budget, self.recorder = chat, budget, recorder

    @plug(COMPACTION_CONFIGURE)
    def configure(self):
        parameters = self.states["config"].get(self.ctx) if "config" in self.states else self.options
        self._compactor = HistoryCompactor(
            self.client,
            self.budget,
            summary_chars=parameters.get("summary_chars", DEFAULT_SUMMARY_CHARS),
            timeout=parameters.get("timeout_seconds", DEFAULT_COMPACTION_TIMEOUT),
            recorder=self.recorder,
        )

    async def apply(self, request, **history):
        return await self._compactor.apply(request, **history)


def factories():
    return {
        "input_budget": ComponentFactory.from_methods(
            BudgetResource,
            plugs=(BudgetResource.configure,),
            resources=lambda instance: {"input_budget": instance},
        ),
        "compaction": ComponentFactory.from_methods(
            CompactionResource,
            plugs=(CompactionResource.configure,),
            resources=lambda instance: {"compaction": instance},
            bind=bind_by_name,
        ),
    }
