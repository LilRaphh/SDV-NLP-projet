from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    return render_template("index.html")


@pages_bp.route("/liste")
def liste():
    return render_template("liste.html")


@pages_bp.route("/aleatoire")
def aleatoire():
    return render_template("aleatoire.html")


@pages_bp.route("/statistiques")
def statistiques():
    return render_template("statistiques.html")


@pages_bp.route("/repartition")
def repartition():
    return render_template("repartition.html")


@pages_bp.route("/reseau")
def reseau():
    return render_template("reseau.html")
