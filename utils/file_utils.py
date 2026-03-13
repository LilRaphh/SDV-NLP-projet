"""
Utilitaires de gestion des fichiers JSON et des répertoires de sortie.
"""

import json
import os
from pathlib import Path
from typing import Any


def load_json(filepath: str | Path) -> Any:
    """
    Charge et retourne le contenu d'un fichier JSON.

    Args:
        filepath: Chemin vers le fichier JSON à lire.

    Returns:
        Données désérialisées (dict, list, etc.).

    Raises:
        FileNotFoundError: Si le fichier n'existe pas.
        json.JSONDecodeError: Si le contenu n'est pas du JSON valide.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(data: Any, filepath: str | Path, indent: int = 2) -> None:
    """
    Sérialise et sauvegarde des données dans un fichier JSON.

    Args:
        data:     Données Python à sérialiser (dict, list, etc.).
        filepath: Chemin de destination du fichier JSON.
        indent:   Indentation pour la lisibilité du JSON (défaut : 2).
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)

    print(f">> Fichier sauvegarde : {path}")


def ensure_output_dir(base_dir: str | Path = "output") -> Path:
    """
    Crée le répertoire de sortie s'il n'existe pas et retourne son chemin.

    Args:
        base_dir: Chemin du répertoire de sortie (défaut : "output/").

    Returns:
        Objet Path vers le répertoire de sortie.
    """
    output_path = Path(base_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    return output_path
