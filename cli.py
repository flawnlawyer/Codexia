#!/usr/bin/env python3
"""
Codexia CLI — The Knowledge Engine for Code
Usage:
    python cli.py analyze <github_url> [--output ./output]
    python cli.py analyze <github_url> --no-docs
"""

import argparse
import json
import os
import sys
import time

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BANNER = r"""
  ██████╗ ██████╗ ██████╗ ███████╗██╗  ██╗██╗ █████╗
 ██╔════╝██╔═══██╗██╔══██╗██╔════╝╚██╗██╔╝██║██╔══██╗
 ██║     ██║   ██║██║  ██║█████╗   ╚███╔╝ ██║███████║
 ██║     ██║   ██║██║  ██║██╔══╝   ██╔██╗ ██║██╔══██║
 ╚██████╗╚██████╔╝██████╔╝███████╗██╔╝ ██╗██║██║  ██║
  ╚═════╝ ╚═════╝ ╚═════╝ ╚══════╝╚═╝  ╚═╝╚═╝╚═╝  ╚═╝
  The Knowledge Engine for Code  |  v1.0.0
"""

COLORS = {
    'reset':  '\033[0m',
    'bold':   '\033[1m',
    'amber':  '\033[38;2;255;184;0m',
    'cyan':   '\033[38;2;0;245;212m',
    'red':    '\033[38;2;255;107;107m',
    'gray':   '\033[38;2;107;114;128m',
    'green':  '\033[38;2;34;197;94m',
}

def c(color: str, text: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"{COLORS.get(color, '')}{text}{COLORS['reset']}"


def step(msg: str) -> None:
    print(f"\n{c('amber', '▶')} {c('bold', msg)}")


def info(msg: str) -> None:
    print(f"  {c('gray', '│')} {msg}")


def success(msg: str) -> None:
    print(f"  {c('green', '✓')} {msg}")


def error(msg: str) -> None:
    print(f"  {c('red', '✗')} {msg}", file=sys.stderr)


def cmd_analyze(args):
    from core import (
        fetch_repository, parse_files, analyze_repository,
        build_graph, generate_docs, save_docs
    )

    print(c('amber', BANNER))
    repo_url = args.repo_url
    output_dir = args.output

    total_start = time.time()

    # ── 1. Fetch ──────────────────────────────────────────────────────────────
    step("Fetching repository...")
    try:
        owner, repo_name, files = fetch_repository(repo_url)
        success(f"Fetched {len(files)} files from {c('cyan', f'{owner}/{repo_name}')}")
    except Exception as e:
        error(f"Failed to fetch repository: {e}")
        sys.exit(1)

    if not files:
        error("No supported source files found in repository.")
        sys.exit(1)

    # ── 2. Parse ──────────────────────────────────────────────────────────────
    step("Parsing code structure...")
    parsed = parse_files(files)
    success(f"Parsed {len(parsed)} modules")

    lang_count: dict[str, int] = {}
    for m in parsed:
        lang_count[m['language']] = lang_count.get(m['language'], 0) + 1
    for lang, count in sorted(lang_count.items(), key=lambda x: -x[1])[:5]:
        info(f"{lang}: {count} file(s)")

    # ── 3. AI Analysis ────────────────────────────────────────────────────────
    step("Running AI analysis...")
    info(f"Analyzing {len(parsed)} modules with Claude...")
    try:
        analysis = analyze_repository(parsed, repo_name)
        success("AI analysis complete")
        arch = analysis['architecture']
        info(f"Type: {arch.get('project_type', 'Unknown')}")
        info(f"Pattern: {arch.get('architecture_pattern', 'Unknown')}")
        info(f"Stack: {', '.join(arch.get('tech_stack', [])[:5])}")
    except Exception as e:
        error(f"AI analysis failed: {e}")
        error("Ensure ANTHROPIC_API_KEY is set in your environment or .env file.")
        sys.exit(1)

    # ── 4. Knowledge Graph ────────────────────────────────────────────────────
    step("Building knowledge graph...")
    graph = build_graph(analysis['modules'])
    success(f"Graph: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges")

    # ── 5. Documentation ──────────────────────────────────────────────────────
    if not args.no_docs:
        step("Generating documentation...")
        docs = generate_docs(analysis, owner)
        docs_path = save_docs(docs, output_dir, repo_name)
        success(f"Documentation saved: {c('cyan', docs_path)}")

    # ── 6. Save JSON outputs ──────────────────────────────────────────────────
    step("Saving analysis artifacts...")
    os.makedirs(output_dir, exist_ok=True)

    analysis_path = os.path.join(output_dir, f"{repo_name}-analysis.json")
    with open(analysis_path, 'w') as f:
        json.dump({**analysis, 'graph': graph, 'owner': owner}, f, indent=2)
    success(f"Full analysis: {c('cyan', analysis_path)}")

    graph_path = os.path.join(output_dir, f"{repo_name}-graph.json")
    with open(graph_path, 'w') as f:
        json.dump(graph, f, indent=2)
    success(f"Graph data: {c('cyan', graph_path)}")

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = time.time() - total_start
    print(f"\n{c('cyan', '─' * 60)}")
    print(f"{c('amber', '  CODEXIA COMPLETE')}  {c('gray', f'({elapsed:.1f}s)')}")
    print(f"{c('cyan', '─' * 60)}")
    print(f"\n  {c('bold', 'Repository:')} {owner}/{repo_name}")
    print(f"  {c('bold', 'Files analyzed:')} {analysis['total_files']}")
    print(f"  {c('bold', 'Output directory:')} {output_dir}/")
    print()
    print(c('gray', "  Tip: Open the Flask UI for interactive visualization:"))
    print(c('gray', "       python app.py"))
    print()


def main():
    parser = argparse.ArgumentParser(
        prog='codexia',
        description='Codexia — The Knowledge Engine for Code'
    )
    subparsers = parser.add_subparsers(dest='command')

    analyze_parser = subparsers.add_parser('analyze', help='Analyze a GitHub repository')
    analyze_parser.add_argument('repo_url', help='GitHub repository URL')
    analyze_parser.add_argument('--output', '-o', default='./output', help='Output directory')
    analyze_parser.add_argument('--no-docs', action='store_true', help='Skip markdown doc generation')

    args = parser.parse_args()

    if args.command == 'analyze':
        cmd_analyze(args)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
