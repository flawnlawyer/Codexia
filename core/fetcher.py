import requests
import base64
import re

GITHUB_API = "https://api.github.com"

RELEVANT_EXTENSIONS = {
    '.py', '.js', '.ts', '.jsx', '.tsx',
    '.java', '.go', '.rb', '.php', '.cs',
    '.cpp', '.c', '.h', '.rs', '.swift',
    '.kt', '.scala', '.vue', '.svelte'
}

SKIP_DIRS = {
    'node_modules', '.git', 'dist', 'build',
    '__pycache__', '.venv', 'venv', 'env',
    'coverage', '.nyc_output', 'vendor'
}

MAX_FILES = 35
MAX_FILE_SIZE = 60000  # bytes


def parse_repo_url(url: str) -> tuple[str, str]:
    url = url.rstrip('/')
    # Handle both https://github.com/owner/repo and owner/repo formats
    match = re.search(r'github\.com/([^/]+)/([^/]+)', url)
    if match:
        return match.group(1), match.group(2).replace('.git', '')
    parts = url.split('/')
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    raise ValueError(f"Cannot parse repo URL: {url}")


def get_default_branch(owner: str, repo: str) -> str:
    url = f"{GITHUB_API}/repos/{owner}/{repo}"
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.json().get('default_branch', 'main')


def fetch_file_tree(owner: str, repo: str, branch: str) -> list[dict]:
    url = f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    data = r.json()
    if data.get('truncated'):
        print("[warn] Tree truncated by GitHub API — large repo, working with partial tree.")
    return data.get('tree', [])


def should_skip(path: str) -> bool:
    parts = path.split('/')
    return any(part in SKIP_DIRS for part in parts)


def fetch_file_content(owner: str, repo: str, path: str) -> str | None:
    url = f"{GITHUB_API}/repos/{owner}/{repo}/contents/{path}"
    r = requests.get(url, timeout=10)
    if r.status_code != 200:
        return None
    data = r.json()
    if isinstance(data, list):  # directory
        return None
    if data.get('encoding') == 'base64':
        try:
            return base64.b64decode(data['content']).decode('utf-8', errors='ignore')
        except Exception:
            return None
    return None


def fetch_repository(repo_url: str) -> tuple[str, str, list[dict]]:
    """
    Returns (owner, repo_name, list_of_file_dicts)
    Each file dict: { path, content, size, extension }
    """
    owner, repo = parse_repo_url(repo_url)
    branch = get_default_branch(owner, repo)
    tree = fetch_file_tree(owner, repo, branch)

    # Filter and prioritize files
    candidates = []
    for item in tree:
        if item['type'] != 'blob':
            continue
        path = item['path']
        if should_skip(path):
            continue
        ext = '.' + path.rsplit('.', 1)[-1].lower() if '.' in path.split('/')[-1] else ''
        if ext not in RELEVANT_EXTENSIONS:
            continue
        size = item.get('size', 0)
        if size > MAX_FILE_SIZE or size == 0:
            continue
        candidates.append({'path': path, 'size': size, 'extension': ext})

    # Prioritize: shorter paths (root-level) first, then by size ascending
    candidates.sort(key=lambda x: (x['path'].count('/'), x['size']))
    candidates = candidates[:MAX_FILES]

    results = []
    for candidate in candidates:
        content = fetch_file_content(owner, repo, candidate['path'])
        if content and content.strip():
            results.append({
                'path': candidate['path'],
                'content': content,
                'size': candidate['size'],
                'extension': candidate['extension']
            })

    return owner, repo, results
