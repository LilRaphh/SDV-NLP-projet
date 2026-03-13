import re
import unicodedata


def slugify_name(name: str) -> str:
    """
    Transforme un nom en slug URL probable.
    Exemple : 'Abou Karam' -> 'abou-karam'
    """
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-{2,}", "-", text)
    return text.strip("-")


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()