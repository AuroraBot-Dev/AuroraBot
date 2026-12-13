"""配置文件编辑的显式 HTTP 契约，不包含本机绝对路径或凭证。"""


def describe_configuration() -> dict:
    def ref(name):
        return {"$ref": f"#/$defs/{name}"}

    def obj(properties, *, optional=()):
        return {
            "type": "object",
            "properties": properties,
            "required": [key for key in properties if key not in optional],
            "additionalProperties": False,
        }

    text = {"type": "string"}
    identity = {"id": ref("StateId")}
    definitions = {
        "ConfigurationField": obj(
            {"title": text, "description": text, "widget": text}, optional=("title", "description", "widget")
        ),
        "ConfigurationUI": obj(
            {
                "title": text,
                "description": text,
                "group": text,
                "named_tables": {"type": "boolean"},
                "fields": {"type": "object", "additionalProperties": ref("ConfigurationField")},
            },
            optional=("title", "description", "group"),
        ),
        "ConfigurationFile": obj(
            {**identity, "state": ref("StateId"), "path": text, "ui": ref("ConfigurationUI")}, optional=("ui",)
        ),
        "ConfigurationDocument": obj({**identity, "content": text, "revision": text}),
        "ConfigurationListRequest": obj({}),
        "ConfigurationListResponse": obj({"result": {"type": "array", "items": ref("ConfigurationFile")}}),
        "ConfigurationGetRequest": obj(identity),
        "ConfigurationGetResponse": obj({"result": ref("ConfigurationDocument")}),
        "ConfigurationSaveRequest": ref("ConfigurationDocument"),
        "ConfigurationSaveResponse": obj({"result": obj({**identity, "restart_required": {"const": True}})}),
    }
    return {
        "$defs": definitions,
        "http": {
            f"configuration{action}": {
                "method": "POST",
                "path": f"/configuration/{action.lower()}",
                "operation": None,
                "request": ref(f"Configuration{action}Request"),
                "response": ref(f"Configuration{action}Response"),
                "error": ref("ErrorResponse"),
            }
            for action in ("List", "Get", "Save")
        },
    }
