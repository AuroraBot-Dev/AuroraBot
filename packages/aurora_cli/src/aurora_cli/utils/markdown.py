"""匹配 Markdown 行内与引用式链接，同时跳过围栏和行内代码。"""

import re

MARKDOWN_LINK = re.compile(
    r"(?P<code>```[\s\S]*?```|~~~[\s\S]*?~~~|`+[^`\n]*`+)"
    r"|(?P<prefix>!?\[[^\]\n]*\]\(\s*<?)"
    r"(?P<target>(?:[^\s()<>]|\([^()\n]*\))+)"
    r"""(?P<suffix>>?(?:\s+(?:"[^"\n]*"|'[^'\n]*'))?\s*\))"""
    r"|(?P<reference>^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*<?)"
    r"(?P<reference_target>[^\s<>]+)(?P<reference_suffix>>?)",
    re.MULTILINE,
)
