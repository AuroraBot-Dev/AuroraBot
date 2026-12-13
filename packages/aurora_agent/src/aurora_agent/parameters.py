"""执行参数的纯数据契约；配置默认值与显式组件参数共用字段定义。"""

DEFAULT_INPUT_CHARS = 128000
DEFAULT_SUMMARY_CHARS = 6000
DEFAULT_COMPACTION_TIMEOUT = 60.0


def react():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"max_iterations": {"type": "integer", "minimum": 1}},
    }


def model_call():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"streaming": {"type": "boolean", "default": True}},
    }


def react_defaults():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"system_prompt": {"type": "string", "default": ""}},
    }


def input_budget():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"max_chars": {"type": "integer", "minimum": 1024, "default": DEFAULT_INPUT_CHARS}},
    }


def compaction():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "tool_result_chars": {"type": "integer", "minimum": 2048, "maximum": 32000, "default": 6000},
            "summary_chars": {"type": "integer", "minimum": 256, "maximum": 16000, "default": DEFAULT_SUMMARY_CHARS},
            "timeout_seconds": {"type": "number", "exclusiveMinimum": 0, "default": DEFAULT_COMPACTION_TIMEOUT},
        },
    }
