import ast
import re
from typing import Any


def extract_python(content: str) -> dict:
    try:
        tree = ast.parse(content)
        functions, classes, imports = [], [], []

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                functions.append(node.name)
            elif isinstance(node, ast.AsyncFunctionDef):
                functions.append(f"async {node.name}")
            elif isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, ast.Import):
                imports.extend(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        return {
            'functions': list(dict.fromkeys(functions))[:20],
            'classes': list(dict.fromkeys(classes))[:10],
            'imports': list(dict.fromkeys(imports))[:20],
        }
    except SyntaxError:
        return _extract_generic(content)


def _extract_generic(content: str) -> dict:
    # JS/TS/Go/Java/etc
    fn_patterns = [
        r'(?:function\s+)(\w+)\s*\(',            # function foo(
        r'(?:async\s+function\s+)(\w+)\s*\(',    # async function foo(
        r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(',  # const foo = (
        r'(\w+)\s*\([^)]*\)\s*\{',               # foo() {
        r'(?:def|func|fn)\s+(\w+)\s*\(',         # def/func/fn foo(
        r'(?:public|private|protected|static)\s+\w+\s+(\w+)\s*\(',  # Java methods
    ]

    functions = []
    for pat in fn_patterns:
        functions.extend(re.findall(pat, content))

    class_patterns = [
        r'class\s+(\w+)',
        r'interface\s+(\w+)',
        r'struct\s+(\w+)',
        r'type\s+(\w+)\s+struct',
    ]
    classes = []
    for pat in class_patterns:
        classes.extend(re.findall(pat, content))

    import_patterns = [
        r'(?:import|require)\s*[({]?\s*["\']([^"\']+)["\']',
        r'from\s+["\']([^"\']+)["\']',
        r'import\s+"([^"]+)"',
    ]
    imports = []
    for pat in import_patterns:
        imports.extend(re.findall(pat, content))

    return {
        'functions': list(dict.fromkeys(functions))[:20],
        'classes': list(dict.fromkeys(classes))[:10],
        'imports': list(dict.fromkeys(imports))[:20],
    }


def detect_language(extension: str) -> str:
    mapping = {
        '.py': 'Python', '.js': 'JavaScript', '.ts': 'TypeScript',
        '.jsx': 'React/JSX', '.tsx': 'React/TSX', '.java': 'Java',
        '.go': 'Go', '.rb': 'Ruby', '.php': 'PHP', '.cs': 'C#',
        '.cpp': 'C++', '.c': 'C', '.h': 'C/C++ Header', '.rs': 'Rust',
        '.swift': 'Swift', '.kt': 'Kotlin', '.scala': 'Scala',
        '.vue': 'Vue', '.svelte': 'Svelte',
    }
    return mapping.get(extension, 'Unknown')


def parse_files(files: list[dict]) -> list[dict]:
    parsed = []
    for f in files:
        ext = f['extension']
        content = f['content']

        if ext == '.py':
            extracted = extract_python(content)
        else:
            extracted = _extract_generic(content)

        parsed.append({
            'path': f['path'],
            'extension': ext,
            'language': detect_language(ext),
            'content_preview': content[:3000],  # truncate for AI
            'full_content_length': len(content),
            'functions': extracted['functions'],
            'classes': extracted['classes'],
            'imports': extracted['imports'],
        })

    return parsed
