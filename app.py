import json
import os
import uuid
import threading
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, session

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from core import (
    fetch_repository, parse_files, analyze_repository,
    build_graph, generate_docs
)

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET', os.urandom(24).hex())

# In-memory store for analysis jobs
# { job_id: { status, progress, result, error } }
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


def run_analysis_job(job_id: str, repo_url: str):
    def update(status: str, progress: int, detail: str = ""):
        with JOBS_LOCK:
            JOBS[job_id].update({
                'status': status,
                'progress': progress,
                'detail': detail,
            })

    try:
        update('running', 5, 'Fetching repository...')
        owner, repo_name, files = fetch_repository(repo_url)

        if not files:
            raise ValueError("No supported source files found in repository.")

        update('running', 20, f'Parsing {len(files)} files...')
        parsed = parse_files(files)

        update('running', 35, f'Running AI analysis on {len(parsed)} modules...')
        analysis = analyze_repository(parsed, repo_name)

        update('running', 80, 'Building knowledge graph...')
        graph = build_graph(analysis['modules'])

        update('running', 90, 'Generating documentation...')
        docs_md = generate_docs(analysis, owner)

        with JOBS_LOCK:
            JOBS[job_id].update({
                'status': 'done',
                'progress': 100,
                'detail': 'Complete',
                'result': {
                    'owner': owner,
                    'repo_name': repo_name,
                    'analysis': analysis,
                    'graph': graph,
                    'docs_md': docs_md,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M UTC')
                }
            })

    except Exception as e:
        with JOBS_LOCK:
            JOBS[job_id].update({
                'status': 'error',
                'progress': 0,
                'error': str(e),
                'detail': f'Error: {e}'
            })


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/analyze', methods=['POST'])
def analyze():
    repo_url = request.form.get('repo_url', '').strip()
    if not repo_url:
        return redirect(url_for('index'))

    job_id = str(uuid.uuid4())[:8]
    with JOBS_LOCK:
        JOBS[job_id] = {
            'status': 'queued',
            'progress': 0,
            'detail': 'Starting...',
            'repo_url': repo_url,
        }

    thread = threading.Thread(target=run_analysis_job, args=(job_id, repo_url), daemon=True)
    thread.start()

    return redirect(url_for('results', job_id=job_id))


@app.route('/results/<job_id>')
def results(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if not job:
        return redirect(url_for('index'))
    return render_template('results.html', job_id=job_id, repo_url=job.get('repo_url', ''))


@app.route('/api/status/<job_id>')
def job_status(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id, {})
    if not job:
        return jsonify({'status': 'not_found'})

    response = {
        'status': job['status'],
        'progress': job['progress'],
        'detail': job.get('detail', ''),
    }

    if job['status'] == 'error':
        response['error'] = job.get('error', 'Unknown error')

    if job['status'] == 'done':
        result = job['result']
        arch = result['analysis']['architecture']
        modules = result['analysis']['modules']
        graph = result['graph']

        response['data'] = {
            'owner': result['owner'],
            'repo_name': result['repo_name'],
            'timestamp': result['timestamp'],
            'total_files': result['analysis']['total_files'],
            'architecture': arch,
            'modules': modules,
            'graph': graph,
            'docs_md': result['docs_md'],
        }

    return jsonify(response)


@app.route('/api/graph/<job_id>')
def graph_data(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id, {})
    if not job or job.get('status') != 'done':
        return jsonify({'nodes': [], 'edges': []})
    return jsonify(job['result']['graph'])


if __name__ == '__main__':
    print("  Codexia Flask UI — http://localhost:5000")
    app.run(debug=True, port=5000)
