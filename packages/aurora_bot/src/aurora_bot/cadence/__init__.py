"""借用运行管理器、世界记录和决策资源，持有自己的订阅与节律任务。"""

from aurora_config import ConfigSpec, ConfigTemplate
from aurora_core.components import ComponentFactory, bind_by_name
from aurora_core.ctx import StateKey

from ..plugins.cadence._meta import CHECKPOINT, CONFIG_STATE, CONFIGURATION, cadence_plugin
from .forwarder import Cadence
from .state import CADENCE_CONFIG, validate_checkpoint

__all__ = ["Cadence", "plugin"]


def plugin():
    config = ConfigSpec(
        CONFIG_STATE, ConfigTemplate("aurora_bot.cadence", "plugin.config.tomls/cadence.toml"), CADENCE_CONFIG
    )
    return cadence_plugin(
        targets={
            **config.targets(CONFIGURATION),
            CHECKPOINT: StateKey(validate_checkpoint),
        },
        components={
            "cadence": ComponentFactory.from_methods(
                lambda ctx, instance_id, options: Cadence(ctx, instance_id=instance_id, owner=options["owner"]),
                plugs=(Cadence.prepare, Cadence.start, Cadence.stop, Cadence.clean),
                resources=lambda instance: {"cadence": instance},
                stop_accepting=Cadence.stop_accepting,
                bind=bind_by_name,
            )
        },
    )
