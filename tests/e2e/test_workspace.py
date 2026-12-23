"""验证统一安装包可加载各功能包。"""

from importlib import metadata


def test_unified_distribution_dependencies(internal_version_range):
    requirements = metadata.requires("aurorabot-ai")
    assert requirements is not None
    for package in ("aurora-bot[litellm,mcp-world,world]", "aurora-cli", "aurora-api", "aurora-world[environment]"):
        assert f"{package}{internal_version_range}" in requirements
