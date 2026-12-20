"""
Simple audio file server for Xiaozhi
Serves audio files from audio_templates folder
"""
from flask import Flask, send_file, jsonify
from flask_cors import CORS
import os
from pathlib import Path

app = Flask(__name__)

_cors_origins_env = os.getenv('CORS_ALLOWED_ORIGINS', '').strip()
if _cors_origins_env == '*':
    CORS(app)
else:
    _allowed_origins = [o.strip() for o in _cors_origins_env.split(',') if o.strip()] or [
        'http://localhost:3000',
        'http://127.0.0.1:3000',
    ]
    CORS(app, origins=_allowed_origins, supports_credentials=True)

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = (BASE_DIR / "data" / "audio_templates").resolve()
DATAHOC_DIR = (BASE_DIR / "data" / "datahoc").resolve()


@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response

@app.route('/api/audio/list', methods=['GET'])
def list_audio():
    """List all available audio files"""
    try:
        files = []
        for file in AUDIO_DIR.glob("*.wav"):
            files.append({
                'name': file.stem,
                'filename': file.name,
                'size': file.stat().st_size,
                'url': f'/api/audio/play/{file.name}'
            })
        
        # Sort by name
        files.sort(key=lambda x: x['name'])
        
        return jsonify({
            'count': len(files),
            'files': files
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/audio/play/<filename>', methods=['GET'])
def play_audio(filename):
    """Serve audio file safely (prevent path traversal)"""
    try:
        safe_name = Path(filename).name
        if not safe_name or safe_name != filename or '..' in filename or '/' in filename or '\\' in filename:
            return jsonify({'error': 'Invalid filename'}), 400

        file_path = (AUDIO_DIR / safe_name).resolve()
        if not str(file_path).startswith(str(AUDIO_DIR)) or not file_path.is_file():
            # Thử tìm trong thư mục datahoc
            datahoc_path = (DATAHOC_DIR / safe_name).resolve()
            if str(datahoc_path).startswith(str(DATAHOC_DIR)) and datahoc_path.is_file():
                file_path = datahoc_path
            else:
                return jsonify({'error': 'File not found'}), 404
        
        # Xác định mimetype phù hợp
        ext = file_path.suffix.lower()
        if ext not in {'.wav', '.mp3', '.ogg', '.m4a'}:
            return jsonify({'error': 'Unsupported media type'}), 400
        mimetype = 'audio/mpeg' if ext == '.mp3' else 'audio/wav'
        
        return send_file(
            file_path,
            mimetype=mimetype,
            as_attachment=False,
            download_name=safe_name
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    host = os.getenv('AUDIO_HOST', '127.0.0.1').strip() or '127.0.0.1'
    port = int(os.getenv('AUDIO_PORT', 5002))
    print(f"🎵 Audio Server ({host}:{port})")
    print(f"📁 Audio directory: {AUDIO_DIR}")
    print(f"📊 Found {len(list(AUDIO_DIR.glob('*.wav')))} audio files")
    app.run(host=host, port=port, debug=False)
