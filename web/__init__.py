from flask import Flask

from .routes.pages import pages_bp
from .routes.noms import noms_bp, get_semantic_index
from .routes.prenoms import prenoms_bp


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.register_blueprint(pages_bp)
    app.register_blueprint(noms_bp)
    app.register_blueprint(prenoms_bp)

    # Démarre la construction de l'index sémantique en background dès le démarrage.
    # Si le fichier .npz existe déjà, le chargement est instantané.
    with app.app_context():
        get_semantic_index()

    return app
