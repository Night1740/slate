"""Syntax highlighting for Slate using regex-based rules (no external deps)."""

import re
from dataclasses import dataclass
from typing import List, Tuple, Optional

# Color keys reference theme.py palette:
# keyword, function, string, number, comment, type, operator, constant, variable, tag, attribute, regex, escape

@dataclass
class Rule:
    pattern: re.Pattern
    tag: str
    priority: int = 0  # higher = applied later (on top)


LANGUAGE_RULES = {
    "python": [
        Rule(re.compile(r"\b(and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|match|case|_)\b"), "keyword"),
        Rule(re.compile(r"\b(None|True|False|Ellipsis|NotImplemented)\b"), "constant"),
        Rule(re.compile(r"\b(self|cls)\b"), "variable"),
        Rule(re.compile(r"@\w+"), "function"),
        Rule(re.compile(r"\b(def|class)\s+(\w+)"), "function", priority=1),  # capture group 2
        Rule(re.compile(r"\"\"\".*?\"\"\"", re.DOTALL), "string"),
        Rule(re.compile(r"'''.*?'''", re.DOTALL), "string"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"#.*"), "comment"),
        Rule(re.compile(r"\b(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?[jJ]?\b"), "number"),
        Rule(re.compile(r"\b[int|str|float|bool|list|dict|set|tuple|bytes|object|type|Callable|Optional|Union|List|Dict|Set|Tuple|Any]\b"), "type"),
    ],
    "javascript": [
        Rule(re.compile(r"\b(break|case|catch|class|const|continue|debugger|default|delete|do|else|export|extends|finally|for|function|if|import|instanceof|new|return|super|switch|this|throw|try|typeof|var|void|while|with|yield|let|await|async|of|from|as|get|set|enum|implements|interface|package|private|protected|public|static)\b"), "keyword"),
        Rule(re.compile(r"\b(null|undefined|true|false|NaN|Infinity)\b"), "constant"),
        Rule(re.compile(r"\b(this|window|document|console|globalThis)\b"), "variable"),
        Rule(re.compile(r"/(?![*/])(?:\[(?:[^\]\\]|\\.)*\]|[^/\n\\]|\\.)+/[gimsuy]*"), "regex"),
        Rule(re.compile(r"`(?:[^`\\$]|\\.|\$\{[^}]*\})*`"), "string"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"//.*"), "comment"),
        Rule(re.compile(r"/\*.*?\*/", re.DOTALL), "comment"),
        Rule(re.compile(r"\b(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?\b"), "number"),
        Rule(re.compile(r"\b(Array|Object|String|Number|Boolean|Function|Promise|Map|Set|Symbol|Date|RegExp|Error|JSON|Math|console)\b"), "type"),
    ],
    "typescript": [
        Rule(re.compile(r"\b(break|case|catch|class|const|continue|debugger|default|delete|do|else|export|extends|finally|for|function|if|import|instanceof|new|return|super|switch|this|throw|try|typeof|var|void|while|with|yield|let|await|async|of|from|as|get|set|enum|implements|interface|package|private|protected|public|static|type|namespace|module|declare|abstract|readonly|infer|keyof|typeof)\b"), "keyword"),
        Rule(re.compile(r"\b(null|undefined|true|false|NaN|Infinity)\b"), "constant"),
        Rule(re.compile(r"\b(this|window|document|console|globalThis)\b"), "variable"),
        Rule(re.compile(r"/(?![*/])(?:\[(?:[^\]\\]|\\.)*\]|[^/\n\\]|\\.)+/[gimsuy]*"), "regex"),
        Rule(re.compile(r"`(?:[^`\\$]|\\.|\$\{[^}]*\})*`"), "string"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"//.*"), "comment"),
        Rule(re.compile(r"/\*.*?\*/", re.DOTALL), "comment"),
        Rule(re.compile(r"\b(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?\b"), "number"),
        Rule(re.compile(r"\b(string|number|boolean|object|symbol|bigint|void|undefined|null|any|never|unknown|Array|Object|String|Number|Boolean|Function|Promise|Map|Set|Symbol|Date|RegExp|Error|JSON|Math|console)\b"), "type"),
    ],
    "html": [
        Rule(re.compile(r"</?[a-zA-Z][a-zA-Z0-9-]*"), "tag"),
        Rule(re.compile(r"\b[a-zA-Z-]+\s*="), "attribute"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"<!--.*?-->", re.DOTALL), "comment"),
        Rule(re.compile(r"&[a-zA-Z]+;"), "escape"),
    ],
    "css": [
        Rule(re.compile(r"[.#]?[a-zA-Z_-][a-zA-Z0-9_-]*\s*\{"), "tag"),
        Rule(re.compile(r"@[a-zA-Z-]+"), "keyword"),
        Rule(re.compile(r"\b[a-zA-Z-]+\s*:"), "attribute"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"/\*.*?\*/", re.DOTALL), "comment"),
        Rule(re.compile(r"#?[0-9a-fA-F]{3,8}\b"), "number"),
        Rule(re.compile(r"\b(\d+\.\d*|\.\d+|\d+)(px|em|rem|%|vh|vw|pt|pc|in|cm|mm|ex|ch)\b"), "number"),
    ],
    "json": [
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"\s*:'), "attribute"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"\b(true|false|null)\b"), "constant"),
        Rule(re.compile(r"\b(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?\b"), "number"),
    ],
    "markdown": [
        Rule(re.compile(r"^#{1,6}\s.*"), "keyword"),
        Rule(re.compile(r"\*\*(.+?)\*\*"), "keyword"),
        Rule(re.compile(r"__(.+?)__"), "keyword"),
        Rule(re.compile(r"\*(.+?)\*"), "keyword"),
        Rule(re.compile(r"_(.+?)_"), "keyword"),
        Rule(re.compile(r"`(.+?)`"), "string"),
        Rule(re.compile(r"```.*?```", re.DOTALL), "string"),
        Rule(re.compile(r"\[([^\]]+)\]\([^)]+\)"), "string"),
        Rule(re.compile(r"^>\s.*"), "comment"),
        Rule(re.compile(r"^-{3,}$"), "comment"),
    ],
    "sql": [
        Rule(re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|FROM|WHERE|JOIN|INNER|LEFT|RIGHT|FULL|ON|GROUP|BY|ORDER|HAVING|LIMIT|OFFSET|UNION|CREATE|DROP|ALTER|TABLE|INDEX|VIEW|DATABASE|SCHEMA|PRIMARY|KEY|FOREIGN|REFERENCES|NOT|NULL|UNIQUE|CHECK|DEFAULT|AUTO_INCREMENT|VALUES|SET|AND|OR|IN|LIKE|BETWEEN|IS|AS|DISTINCT|CASE|WHEN|THEN|ELSE|END)\b", re.IGNORECASE), "keyword"),
        Rule(re.compile(r"\b(INT|VARCHAR|TEXT|DATE|TIMESTAMP|BOOLEAN|FLOAT|DOUBLE|DECIMAL|CHAR|BLOB)\b", re.IGNORECASE), "type"),
        Rule(re.compile(r"'[^']*'"), "string"),
        Rule(re.compile(r"--.*"), "comment"),
        Rule(re.compile(r"/\*.*?\*/", re.DOTALL), "comment"),
        Rule(re.compile(r"\b\d+\b"), "number"),
    ],
    "shell": [
        Rule(re.compile(r"\b(if|then|else|elif|fi|for|while|until|do|done|case|esac|function|return|exit|break|continue|export|local|readonly|declare|source|alias|unalias|set|unset|shift|trap|wait|eval|exec)\b"), "keyword"),
        Rule(re.compile(r"\$\{[^}]+\}|\$[a-zA-Z_][a-zA-Z0-9_]*"), "variable"),
        Rule(re.compile(r'"(?:[^"\\]|\\.)*"'), "string"),
        Rule(re.compile(r"'(?:[^'\\]|\\.)*'"), "string"),
        Rule(re.compile(r"#.*"), "comment"),
        Rule(re.compile(r"\b\d+\b"), "number"),
    ],
}

EXTENSION_MAP = {
    ".py": "python",
    ".pyw": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "css",
    ".less": "css",
    ".json": "json",
    ".jsonl": "json",
    ".md": "markdown",
    ".markdown": "markdown",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".fish": "shell",
    ".ps1": "shell",
    ".bat": "shell",
    ".cmd": "shell",
    ".xml": "html",
    ".svg": "html",
    ".yaml": "markdown",
    ".yml": "markdown",
    ".toml": "markdown",
    ".ini": "markdown",
    ".cfg": "markdown",
    ".conf": "markdown",
    ".dockerfile": "shell",
    ".gitignore": "markdown",
    ".env": "markdown",
}

# Short ASCII tags (render in every font; emoji/Nerd-Font glyphs show as
# squares in Tk). Shown left of the filename in tabs (when wide) and Explorer.
FILE_ICONS = {
    "python": "PY",
    "javascript": "JS",
    "typescript": "TS",
    "html": "<>",
    "css": "#",
    "json": "{}",
    "markdown": "MD",
    "sql": "DB",
    "shell": ">_",
    "text": "",
}


def detect_language(path: Optional[str], content: str = "") -> str:
    if path:
        ext = "." + path.split(".")[-1].lower() if "." in path else ""
        if ext in EXTENSION_MAP:
            return EXTENSION_MAP[ext]
    # Shebang detection
    if content.startswith("#!"):
        if "python" in content.splitlines()[0]:
            return "python"
        if "bash" in content.splitlines()[0] or "sh" in content.splitlines()[0]:
            return "shell"
    return "text"


def get_rules(language: str) -> List[Rule]:
    return LANGUAGE_RULES.get(language, [])


def get_file_icon(language: str) -> str:
    return FILE_ICONS.get(language, FILE_ICONS["text"])