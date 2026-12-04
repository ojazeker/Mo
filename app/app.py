#!/usr/bin/env python3
"""Mo Printer: Flask web app for printing Momir Basic creatures and tokens."""

import secrets
from pathlib import Path

from flask import Flask, render_template, send_file

from .importer.paths import DATA_DIR
from .routes import admin, avatars, cards, decklist, search, stats, tokens, top8
from .routes import print as print_routes

app = Flask(__name__, template_folder='templates', static_folder='static')


def _secret_key() -> str:
    """Persistent secret for session cookies, generated once per device."""
    key_path = DATA_DIR / 'flask_secret_key'
    if key_path.exists():
        return key_path.read_text().strip()
    key = secrets.token_hex(32)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(key)
    key_path.chmod(0o600)
    return key


app.secret_key = _secret_key()

# Register blueprints
app.register_blueprint(cards.bp)
app.register_blueprint(tokens.bp)
app.register_blueprint(print_routes.bp)
app.register_blueprint(avatars.bp)
app.register_blueprint(decklist.bp)
app.register_blueprint(search.bp)
app.register_blueprint(stats.bp)
app.register_blueprint(top8.bp)
app.register_blueprint(admin.bp)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/v2')
@app.route('/v2/<path:subpath>')
def v2_app(subpath=''):
    """Serve the Vue 3 frontend (built by Vite into static/v2/).

    All /v2 paths return the SPA's index.html; its assets load from
    /static/v2/ via the normal static route.
    """
    index_file = Path(app.static_folder) / 'v2' / 'index.html'
    if not index_file.exists():
        return 'Mo v2 frontend not built yet. Run: cd frontend && npm run build', 404
    return send_file(index_file)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)