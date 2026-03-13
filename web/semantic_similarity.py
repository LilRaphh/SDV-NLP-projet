from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any, Dict, List, Optional

from rapidfuzz.distance import Levenshtein

import numpy as np
from sentence_transformers import SentenceTransformer

# Patterns pour extraire les relations étymologiques depuis le texte brut
_VARIANT_PATTERNS = [
    r"variante\s+(?:orthographique\s+)?d[eu]\s+([A-ZÀ-Ÿa-zà-ÿ][a-zà-ÿ\-]+)",
    r"dérivé[e]?\s+d[eu]\s+([A-ZÀ-Ÿa-zà-ÿ][a-zà-ÿ\-]+)",
    r"forme\s+\w+\s+d[eu]\s+(?:prénom\s+|nom\s+)?([A-ZÀ-Ÿ][a-zà-ÿ\-]+)",
    r"équivalent\s+d[eu]\s+([A-ZÀ-Ÿ][a-zà-ÿ\-]+)",
    r"(?:voir|cf\.?)\s+(?:ce\s+nom\s+|le\s+nom\s+)?([A-ZÀ-Ÿ][a-zà-ÿ\-]+)",
    r"(?:même\s+origine\s+que|même\s+racine\s+que)\s+([A-ZÀ-Ÿ][a-zà-ÿ\-]+)",
    r"(?:diminutif|hypocristique)\s+d[eu]\s+([A-ZÀ-Ÿ][a-zà-ÿ\-]+)",
]
_ETYMO_PATTERNS = [
    r"du\s+latin\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"du\s+grec\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"de\s+l['\s]hébreu\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"de\s+l['\s]arabe\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"du\s+germanique\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"du\s+celtique\s+[«\"']?([a-zA-Zà-ÿ\-]+)[»\"']?",
    r"signifi(?:e|ant)\s+[«\"']([^»\"']{2,30})[»\"']",
]


def extract_variant_roots(text: str) -> List[str]:
    """Extrait les noms dont ce nom est une variante/dérivé."""
    roots = []
    for pattern in _VARIANT_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            word = m.group(1).strip().rstrip(".,;:")
            if word.lower() not in ("ce", "cet", "cette", "nom", "prénom") and len(word) > 1:
                roots.append(word)
    return list(dict.fromkeys(roots))  # déduplique en gardant l'ordre


def extract_etymo_roots(text: str) -> List[str]:
    """Extrait les racines étymologiques (latin, grec, hébreu…) et leur sens."""
    roots = []
    for pattern in _ETYMO_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            word = m.group(1).strip().rstrip(".,;:")
            if len(word) > 1:
                roots.append(word)
    return list(dict.fromkeys(roots))

DEFAULT_MODEL = "dangvantuan/sentence-camembert-base"


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str = DEFAULT_MODEL) -> SentenceTransformer:
    """
    Charge le modèle une seule fois.
    """
    return SentenceTransformer(model_name)


def normalize_text(text: Optional[str]) -> str:
    """
    Normalisation légère pour le texte libre.
    """
    if not text:
        return ""

    text = text.strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_name(name: Optional[str]) -> str:
    """
    Normalisation plus agressive pour les noms.
    Exemple : 'Du Pont' -> 'dupont'
    """
    text = normalize_text(name)
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def safe_join(values: List[str]) -> str:
    cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return ", ".join(cleaned)


def build_semantic_text(entry: Dict[str, Any]) -> str:
    """
    Construit un texte riche pour l'embedding.
    Extrait automatiquement les variantes et racines étymologiques du texte brut
    pour que des noms comme Pierre/Pierric (même racine) soient proches dans l'espace vectoriel.
    """
    labels = entry.get("origin_labels") or {}

    name = entry.get("name", "")
    summary = entry.get("origin_summary", "")
    raw_text = entry.get("origin_text_raw", "") or entry.get("origin", "")

    # Extraction automatique depuis le texte brut
    variant_roots = extract_variant_roots(raw_text)
    etymo_roots   = extract_etymo_roots(raw_text)

    # Labels structurés (quand disponibles)
    countries  = safe_join(labels.get("countries", []))
    regions    = safe_join(labels.get("regions", []))
    departments = safe_join(labels.get("departments", []))
    roots      = safe_join(labels.get("linguistic_roots", []) + etymo_roots)
    markers    = safe_join(labels.get("ethnic_or_cultural_markers", []))

    parts = [
        f"Nom : {name}",
    ]
    if summary:
        parts.append(f"Résumé : {summary}")
    if variant_roots:
        # Répété intentionnellement pour augmenter le poids sémantique de la relation
        parts.append(f"Variante de : {', '.join(variant_roots)}")
        parts.append(f"Même famille que : {', '.join(variant_roots)}")
    if etymo_roots:
        parts.append(f"Racines : {', '.join(etymo_roots)}")
    if raw_text:
        parts.append(f"Origine : {raw_text}")
    if countries:
        parts.append(f"Pays : {countries}")
    if regions:
        parts.append(f"Régions : {regions}")
    if roots:
        parts.append(f"Racines linguistiques : {roots}")
    if markers:
        parts.append(f"Marqueurs culturels : {markers}")

    return " | ".join(parts)


def embed_texts(
    texts: List[str],
    model_name: str = DEFAULT_MODEL,
    progress_callback=None,
    batch_size: int = 256,
) -> np.ndarray:
    """
    Génère des embeddings normalisés.
    Comme ils sont déjà normalisés, le produit scalaire = similarité cosinus.
    progress_callback(done, total) est appelé après chaque batch si fourni.
    """
    if not texts:
        return np.empty((0, 0), dtype=np.float32)

    model = get_embedding_model(model_name)

    if progress_callback is None:
        embeddings = model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embeddings.astype(np.float32)

    total = len(texts)
    all_embeddings = []
    for i in range(0, total, batch_size):
        batch = texts[i : i + batch_size]
        emb = model.encode(
            batch,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        all_embeddings.append(emb.astype(np.float32))
        progress_callback(min(i + len(batch), total), total)
    return np.vstack(all_embeddings)


def name_similarity(name_a: Optional[str], name_b: Optional[str]) -> float:
    """
    Similarité lexicale entre deux noms via distance de Levenshtein normalisée.
    Utilisée comme score lexical dans le score hybride (sémantique + lexical).
    """
    a = normalize_name(name_a)
    b = normalize_name(name_b)

    if not a or not b:
        return 0.0

    return 1.0 - Levenshtein.normalized_distance(a, b)


def prepare_semantic_index(
    entries: List[Dict[str, Any]],
    model_name: str = DEFAULT_MODEL,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    Prépare l'index sémantique une seule fois.
    progress_callback(done, total) est appelé pendant l'encodage si fourni.
    """
    valid_entries: List[Dict[str, Any]] = []
    texts: List[str] = []

    for entry in entries:
        text = build_semantic_text(entry)
        if text.strip():
            valid_entries.append(entry)
            texts.append(text)

    embeddings = embed_texts(texts, model_name=model_name, progress_callback=progress_callback)

    return {
        "entries": valid_entries,
        "texts": texts,
        "embeddings": embeddings,
        "model_name": model_name,
    }


def find_entry_by_name(entries: List[Dict[str, Any]], query_name: str) -> Optional[Dict[str, Any]]:
    """
    Recherche exacte normalisée dans la base.
    """
    target = normalize_name(query_name)

    for entry in entries:
        if normalize_name(entry.get("name")) == target:
            return entry

    return None


def search_semantic_neighbors(
    query_name: str,
    query_text: str,
    semantic_index: Dict[str, Any],
    top_k: int = 8,
    min_semantic_score: float = 0.30,
    min_hybrid_score: float = 0.36,
    semantic_weight: float = 0.80,
    filter_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Retourne les entrées les plus proches.
    Score final = combinaison sémantique + lexicale.
    filter_type: si "nom" ou "prenom", restreint les résultats à ce type.
    """
    entries = semantic_index["entries"]
    embeddings = semantic_index["embeddings"]
    model_name = semantic_index["model_name"]

    if len(entries) == 0 or embeddings.size == 0:
        return []

    query_embedding = embed_texts([query_text], model_name=model_name)[0]

    # embeddings normalisés => dot product = cosine similarity
    semantic_scores = embeddings @ query_embedding

    results: List[Dict[str, Any]] = []
    normalized_query_name = normalize_name(query_name)

    for idx, entry in enumerate(entries):
        candidate_name = entry.get("name", "")
        candidate_normalized = normalize_name(candidate_name)

        if candidate_normalized == normalized_query_name:
            continue

        if filter_type and entry.get("type") != filter_type:
            continue

        semantic_score = float(semantic_scores[idx])
        lexical_score = name_similarity(query_name, candidate_name)

        hybrid_score = (
            semantic_weight * semantic_score
            + (1.0 - semantic_weight) * lexical_score
        )

        if semantic_score < min_semantic_score and hybrid_score < min_hybrid_score:
            continue

        results.append(
            {
                "name": candidate_name,
                "type": entry.get("type", "nom"),
                "semantic_score": round(semantic_score, 4),
                "lexical_score": round(lexical_score, 4),
                "hybrid_score": round(hybrid_score, 4),
                "origin_summary": entry.get("origin_summary", ""),
                "origin_text_raw": entry.get("origin_text_raw", ""),
                "origin_labels": entry.get("origin_labels", {}),
                "confidence": entry.get("confidence"),
            }
        )

    results.sort(key=lambda x: x["hybrid_score"], reverse=True)
    return results[:top_k]


def find_similar_entries_from_dataset(
    query_name: str,
    entries: List[Dict[str, Any]],
    top_k: int = 8,
) -> List[Dict[str, Any]]:
    """
    Fonction haut niveau :
    - retrouve l'entrée du nom
    - construit son texte
    - prépare l'index
    - cherche les voisins sémantiques
    """
    semantic_index = prepare_semantic_index(entries)
    entry = find_entry_by_name(entries, query_name)

    if entry:
        query_text = build_semantic_text(entry)
    else:
        # fallback si le nom n'existe pas encore dans la base
        query_text = f"Nom : {query_name}"

    return search_semantic_neighbors(
        query_name=query_name,
        query_text=query_text,
        semantic_index=semantic_index,
        top_k=top_k,
    )