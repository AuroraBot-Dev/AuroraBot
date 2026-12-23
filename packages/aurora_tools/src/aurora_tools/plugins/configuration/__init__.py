"""可选配置桥；参数归实际消费能力，不承载应用拓扑。"""

from aurora_config import ConfigSchema, ConfigSpec, ConfigTemplate

from ... import parameters
from ._meta import EXECUTOR, EXECUTOR_STATE, configuration_plugin


def plugin():
    spec = ConfigSpec(
        EXECUTOR_STATE,
        ConfigTemplate(__package__, "plugin.config.tomls/executor.toml"),
        ConfigSchema(parameters.executor()),
    )
    return configuration_plugin(targets=spec.targets(EXECUTOR), components={})
