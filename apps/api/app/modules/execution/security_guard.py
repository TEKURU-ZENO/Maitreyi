import ast
import re

BANNED_PYTHON_MODULES = {
    "socket",
    "subprocess",
    "ctypes",
    "multiprocessing",
    "urllib",
    "http",
    "ftplib",
    "telnetlib",
    "webbrowser",
    "pty",
    "shutil",
    "signal",
    "importlib",
    "builtins",
}

BANNED_PYTHON_ATTRS = {
    "system",
    "popen",
    "spawnl",
    "spawnle",
    "spawnlp",
    "spawnv",
    "spawnve",
    "execv",
    "execve",
    "execl",
    "fork",
    "kill",
    "remove",
    "unlink",
    "rmdir",
    "removedirs",
    "chmod",
    "chown",
    "__subclasses__",
    "__loader__",
}

BANNED_JS_PATTERNS = [
    (re.compile(r"\bchild_process\b"), "child_process spawning is prohibited inside the sandbox"),
    (re.compile(r"\brequire\s*\(\s*['\"](?:net|dgram|tls|http|https|dns|cluster|worker_threads)['\"]\s*\)"), "network/process modules are prohibited"),
    (re.compile(r"\bprocess\.binding\b|\bprocess\.dlopen\b|\bprocess\.kill\b"), "native process bindings are prohibited"),
    (re.compile(r"\bfs\.(?:rmSync|rmdirSync|unlinkSync|writeFileSync|readFileSync)\b"), "filesystem access is prohibited in solution functions"),
]

BANNED_COMPILED_PATTERNS = [
    (re.compile(r"\bsystem\s*\(|\bfork\s*\(|\bexecve?\s*\(|\bpopen\s*\("), "OS process spawning is prohibited"),
    (re.compile(r"Runtime\.getRuntime\(\)\.exec|ProcessBuilder"), "Java process execution is prohibited"),
    (re.compile(r"java\.net\.|sys/socket\.h|netinet/in\.h"), "Network sockets are prohibited inside the execution sandbox"),
]


class SandboxSecurityViolation(ValueError):
    """Raised when submitted candidate source code attempts prohibited host/network/process operations."""


def inspect_candidate_source_security(language: str, source_code: str) -> None:
    if len(source_code) > 100_000:
        raise SandboxSecurityViolation("Source code exceeds 100 KB limit.")

    if language == "python":
        _inspect_python_source(source_code)
    elif language == "javascript":
        for rx, reason in BANNED_JS_PATTERNS:
            if rx.search(source_code):
                raise SandboxSecurityViolation(reason)
    elif language in {"java", "cpp"}:
        for rx, reason in BANNED_COMPILED_PATTERNS:
            if rx.search(source_code):
                raise SandboxSecurityViolation(reason)


def _inspect_python_source(source_code: str) -> None:
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        # Let normal compilation error reporting handle invalid syntax
        return

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in BANNED_PYTHON_MODULES:
                    raise SandboxSecurityViolation(
                        f"Importing restricted system/network module '{root}' is prohibited."
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".")[0]
                if root in BANNED_PYTHON_MODULES:
                    raise SandboxSecurityViolation(
                        f"Importing from restricted module '{root}' is prohibited."
                    )
        elif isinstance(node, ast.Attribute):
            if node.attr in BANNED_PYTHON_ATTRS:
                raise SandboxSecurityViolation(
                    f"Accessing restricted system attribute '{node.attr}' is prohibited."
                )
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"__import__", "eval", "exec", "open", "compile"}:
                raise SandboxSecurityViolation(
                    f"Calling restricted builtin '{node.func.id}()' is prohibited."
                )
