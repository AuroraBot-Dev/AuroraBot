"""模型 profile 和角色绑定配置声明。"""

from aurora_config import ConfigSpec, ConfigTemplate

from .config import BINDINGS_SCHEMA, PROFILE_SCHEMA, check_bindings
from .plugins.configuration._meta import BINDINGS, CONFIG, PROFILES, ROLES, configuration_plugin


def plugin():
    profiles = ConfigSpec(CONFIG, ConfigTemplate("aurora_model", "plugin.config.tomls/profiles.toml"), PROFILE_SCHEMA)
    roles = ConfigSpec(
        BINDINGS,
        ConfigTemplate("aurora_model", "plugin.config.tomls/bindings.toml"),
        BINDINGS_SCHEMA,
        check=check_bindings,
    )
    return configuration_plugin(targets={**profiles.targets(PROFILES), **roles.targets(ROLES)}, components={})
