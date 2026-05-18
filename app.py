import os, json, uuid, time, threading
from flask import Flask, render_template, request, jsonify
import yt_dlp

app = Flask(__name__)
DOWNLOAD_DIR = '/downloads'
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

jobs = {}

QUALITY_FORMATS = {
    'best':  'bestvideo+bestaudio/best',
    '2160p': 'bestvideo[height<=2160]+bestaudio/best',
    '1080p': 'bestvideo[height<=1080]+bestaudio/best',
    '720p':  'bestvideo[height<=720]+bestaudio/best',
    '480p':  'bestvideo[height<=480]+bestaudio/best',
    'audio': 'bestaudio/best',
}

def human_size(b):
    if not b: return '?'
    for u in ['B', 'KB', 'MB', 'GB']:
        if b < 1024: return f'{b:.1f} {u}'
        b /= 1024
    return f'{b:.1f} TB'

def fmt_duration(s):
    if not s: return ''
    h, r = divmod(int(s), 3600)
    m, s = divmod(r, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


class JobLogger:
    """Captures yt-dlp log output into the job dict so the UI can display it."""
    def __init__(self, job):
        self._job = job

    def _append(self, msg):
        if not msg:
            return
        logs = self._job['logs']
        logs.append(msg)
        if len(logs) > 50:
            logs.pop(0)

    def debug(self, msg):
        # yt-dlp routes all non-debug output through debug(); skip actual debug lines
        if msg.startswith('[debug]'):
            return
        self._append(msg)

    def warning(self, msg):
        self._append(f'WARNING: {msg}')

    def error(self, msg):
        self._append(f'ERROR: {msg}')


def run_download(job_id, url, quality):
    job = jobs[job_id]
    phases = [0]

    def hook(d):
        if d['status'] == 'downloading':
            dl  = d.get('downloaded_bytes', 0)
            tot = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            job.update({
                'status':      'downloading',
                'percent':     round(dl / tot * 100, 1) if tot else 0,
                'speed':       d.get('_speed_str', '').strip(),
                'eta':         d.get('_eta_str', '').strip(),
                'downloaded':  human_size(dl),
                'total':       human_size(tot),
                'phase_label': 'Downloading audio' if phases[0] else 'Downloading video',
            })
        elif d['status'] == 'finished':
            phases[0] += 1
            job.update({'status': 'merging', 'percent': 99,
                        'speed': '', 'eta': '', 'phase_label': 'Merging streams...'})

    is_audio = quality == 'audio'
    opts = {
        'format':         QUALITY_FORMATS.get(quality, QUALITY_FORMATS['best']),
        'outtmpl':        f'{DOWNLOAD_DIR}/%(title)s.%(ext)s',
        'progress_hooks': [hook],
        'logger':         JobLogger(job),
    }
    if is_audio:
        opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]
    else:
        opts['merge_output_format'] = 'mkv'

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
        job.update({'status': 'done', 'percent': 100,
                    'title': info.get('title', ''), 'phase_label': 'Complete'})
    except Exception as e:
        job.update({'status': 'error', 'error': str(e), 'phase_label': 'Failed'})


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/info', methods=['POST'])
def api_info():
    url = (request.json or {}).get('url', '').strip()
    if not url:
        return jsonify({'error': 'No URL'}), 400
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
            info = ydl.extract_info(url, download=False)
        return jsonify({
            'title':    info.get('title'),
            'thumbnail':info.get('thumbnail'),
            'duration': fmt_duration(info.get('duration')),
            'uploader': info.get('uploader') or info.get('channel'),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/download', methods=['POST'])
def api_download():
    data    = request.json or {}
    url     = data.get('url', '').strip()
    quality = data.get('quality', 'best')
    if not url:
        return jsonify({'error': 'No URL'}), 400

    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        'status': 'starting', 'percent': 0, 'title': url,
        'speed': '', 'eta': '', 'downloaded': '0 B', 'total': '?',
        'error': None, 'phase_label': 'Starting…', 'url': url,
        'logs': ['Job queued, connecting to YouTube…'],
    }
    threading.Thread(target=run_download, args=(job_id, url, quality), daemon=True).start()
    return jsonify({'job_id': job_id})


# Simple polling endpoint — frontend calls this every 500 ms
@app.route('/api/status/<job_id>')
def api_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({'status': 'error', 'error': 'Job not found'}), 404
    return jsonify(job)


@app.route('/api/files')
def api_files():
    out = []
    for f in os.listdir(DOWNLOAD_DIR):
        p = os.path.join(DOWNLOAD_DIR, f)
        if os.path.isfile(p) and not f.startswith('.') and not f.endswith('.part'):
            sz = os.path.getsize(p)
            out.append({'name': f, 'size_str': human_size(sz),
                        'modified': os.path.getmtime(p)})
    out.sort(key=lambda x: x['modified'], reverse=True)
    return jsonify(out)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, threaded=True)
