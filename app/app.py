#!/usr/bin/env python3
"""Mo Printer: Flask web app for printing Momir Basic creatures and tokens."""

from pathlib import Path

from flask import Flask, render_template, send_file

from .routes import cards, tokens, avatars, decklist, search, stats, top8
from .routes import print as print_routes

app = Flask(__name__, template_folder='templates', static_folder='static')

# Register blueprints
app.register_blueprint(cards.bp)
app.register_blueprint(tokens.bp)
app.register_blueprint(print_routes.bp)
app.register_blueprint(avatars.bp)
app.register_blueprint(decklist.bp)
app.register_blueprint(search.bp)
app.register_blueprint(stats.bp)
app.register_blueprint(top8.bp)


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