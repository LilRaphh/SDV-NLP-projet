"""
Configuration centrale du projet - optimisé Mac (Ollama + Metal).

Un seul endroit pour tout changer : modèle, backend, paramètres de génération.
"""

# ─── Backend LLM actif ────────────────────────────────────────────────────────
LLM_BACKEND = "ollama"


# ─── Configuration Ollama ─────────────────────────────────────────────────────
#
# Ollama utilise automatiquement le GPU via Metal sur Apple Silicon (M1/M2/M3).
# Sur Intel Mac, il tourne sur CPU - fonctionnel mais plus lent.
#
# Modèles recommandés sur Mac :
#
#  Modèle                  | Taille disque | RAM requise | Qualité | Vitesse sur M-chip
#  ------------------------|---------------|-------------|---------|-------------------
#  mistral:7b              |  4.1 Go       |  8 Go RAM   | ***     | ***  <- default
#  mistral:7b-instruct     |  4.1 Go       |  8 Go RAM   | ***   | ***
#  mixtral:8x7b            | 26 Go         | 48 Go RAM   | *****| *
#  mixtral:8x7b-instruct   | 26 Go         | 48 Go RAM   | *****| *
#  mistral-nemo            |  7.1 Go       | 16 Go RAM   | **** | **
#  llama3.1:8b             |  4.7 Go       |  8 Go RAM   | ***   | ***  (alternative)
#
# -> Sur MacBook avec 8 Go RAM  : mistral:7b
# -> Sur MacBook avec 16 Go RAM : mistral-nemo  (meilleur en français)
# -> Sur Mac Studio/Pro 32+ Go  : mixtral:8x7b  (qualité maximale)

OLLAMA_HOST  = "http://localhost:11434"
OLLAMA_MODEL = "mistral:7b"


# ─── Paramètres de génération ─────────────────────────────────────────────────
MAX_TOKENS  = 2048
TEMPERATURE = 0.1    # Faible = réponses plus déterministes (bon pour le JSON)


# ─── Autres backends (non utilisés par défaut) ────────────────────────────────
# HuggingFace (déconseillé sur Mac - MPS instable, torch ~3 Go)
HF_MODEL_ID    = "mistralai/Mistral-7B-Instruct-v0.3"
HF_DEVICE      = "mps"        # Metal Performance Shaders sur Apple Silicon
HF_LOAD_IN_8BIT = False
HF_LOAD_IN_4BIT = False
HF_TOKEN       = None

# LM Studio
LMSTUDIO_HOST  = "http://localhost:1234"
LMSTUDIO_MODEL = "local-model"


# ─── Base géographique ──────────────────────────────────────────────────────
# Chaque entrée : (regex à chercher dans le texte, [lat, lng], label, pays)
GEO_RULES = [
    # Régions françaises spécifiques
    (r'\b(breton|bretagne|armorique)\b',           [48.2, -3.0],   "Bretagne",        "France"),
    (r'\b(normand|normandie)\b',                    [49.1, 0.5],    "Normandie",       "France"),
    (r'\b(alsacien|alsace|alsacienne)\b',           [48.5, 7.5],    "Alsace",          "France"),
    (r'\b(basque|pays basque)\b',                   [43.3, -1.6],   "Pays Basque",     "France/Espagne"),
    (r'\b(occitan|languedoc|provence|gascon)\b',    [43.8, 3.5],    "Sud de la France","France"),
    (r'\b(auvergne|massif central)\b',              [45.4, 3.1],    "Auvergne",        "France"),
    (r'\b(lorraine|champagne|picardie)\b',          [49.0, 5.5],    "Nord-Est France", "France"),
    (r'\b(bourgogne|franche.comté)\b',              [47.0, 4.8],    "Bourgogne",       "France"),
    (r'\b(flandre|flamand)\b',                      [50.8, 2.8],    "Flandre",         "Belgique/France"),
    # France générique
    (r'\b(france|français|gaulois|gaule|franc)\b',  [46.6, 2.3],    "France",          "France"),
    # Péninsule ibérique
    (r'\b(espagnol|espagne|castillan|catalan|ibérique)\b', [40.4, -3.7], "Espagne",   "Espagne"),
    (r'\b(portugais|portugal)\b',                   [38.7, -9.1],   "Portugal",        "Portugal"),
    # Îles britanniques
    (r'\b(anglais|angleterre|britannique|saxon)\b', [51.5, -1.0],   "Angleterre",      "Royaume-Uni"),
    (r'\b(irlandais|irlande|celtique|gaélique)\b',  [53.3, -8.0],   "Irlande",         "Irlande"),
    (r'\b(écossais|écosse)\b',                      [56.5, -4.2],   "Écosse",          "Royaume-Uni"),
    # Germanique / Europe centrale
    (r'\b(germanique|allemand|allemagne|germain)\b',[51.2, 10.4],   "Allemagne",       "Allemagne"),
    (r'\b(néerlandais|flamand|pays.bas|hollandais)\b',[52.4, 5.3],  "Pays-Bas",        "Pays-Bas"),
    (r'\b(autrichien|autriche)\b',                  [47.8, 13.0],   "Autriche",        "Autriche"),
    (r'\b(suisse|helvétique)\b',                    [46.8, 8.2],    "Suisse",          "Suisse"),
    # Scandinave
    (r'\b(viking|norrois|scandinave|nordique)\b',   [61.0, 8.5],    "Scandinavie",     "Norvège/Suède"),
    (r'\b(norvégien|norvège)\b',                    [60.5, 8.5],    "Norvège",         "Norvège"),
    (r'\b(suédois|suède)\b',                        [62.0, 15.0],   "Suède",           "Suède"),
    (r'\b(danois|danemark)\b',                      [56.0, 10.0],   "Danemark",        "Danemark"),
    # Europe de l'Est / Slave
    (r'\b(slave|polonais|pologne|tchèque|bohème)\b',[50.0, 19.9],   "Pologne",         "Europe de l'Est"),
    (r'\b(russe|russie)\b',                         [55.7, 37.6],   "Russie",          "Russie"),
    (r'\b(hongrois|hongrie|magyar)\b',              [47.5, 19.0],   "Hongrie",         "Hongrie"),
    # Méditerranée
    (r'\b(latin|romain|rome|italie|italien)\b',     [41.9, 12.5],   "Italie",          "Italie"),
    (r'\b(grec|grèce|hellène|hellénique)\b',        [37.9, 23.7],   "Grèce",           "Grèce"),
    # Proche-Orient / Afrique du Nord
    (r'\b(hébreu|hébraïque|juif|israël)\b',         [31.8, 35.2],   "Proche-Orient",   "Israël"),
    (r'\b(arabe|arabe|islam|musulman|oriental)\b',  [24.7, 46.7],   "Monde arabe",     "Arabie/Moyen-Orient"),
    (r'\b(berbère|amazigh|maghrébin|maroc|algérie|tunisie)\b',[31.8,-7.1],"Maghreb",  "Afrique du Nord"),
    (r'\b(turc|ottoman|turquie)\b',                 [39.9, 32.9],   "Turquie",         "Turquie"),
    # Afrique subsaharienne
    (r'\b(africain|afrique subsaharienne|wolof|bambara)\b',[5.0,20.0],"Afrique",      "Afrique"),
    # Asie
    (r'\b(chinois|chine)\b',                        [35.9, 104.2],  "Chine",           "Chine"),
    # Amérique
    (r'\b(américain|canada|québécois|québec)\b',    [45.5, -73.6],  "Québec",          "Canada"),
]