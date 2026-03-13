"""
Client LLM local centralisé - Backend Ollama (optimisé Mac / Apple Silicon).

Ollama expose une API REST locale et utilise Metal automatiquement sur M1/M2/M3.
Aucune dépendance Python lourde : un simple appel HTTP suffit.

Backends supportés (configurables dans config.py) :
  - ollama      : API REST native - recommande sur Mac  OK
  - lmstudio    : API compatible OpenAI (http://localhost:1234)
  - huggingface : inférence via `transformers` (déconseillé sur Mac)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config


# ─── Backend Ollama ───────────────────────────────────────────────────────────

class _OllamaBackend:
    """
    Backend utilisant l'API REST native d'Ollama.

    Sur Apple Silicon, Ollama délègue automatiquement au GPU via Metal -
    aucune configuration requise, c'est transparent.

    Pré-requis :
        1. Installer Ollama : brew install ollama
        2. Lancer le serveur : ollama serve   (ou l'app Ollama.app)
        3. Télécharger le modèle : ollama pull mistral:7b
    """

    def __init__(self, host: str, model: str):
        """
        Initialise le backend et vérifie la connexion à Ollama.

        Args:
            host:  URL de l'instance Ollama (ex: "http://localhost:11434").
            model: Identifiant du modèle (ex: "mistral:7b").
        """
        import requests
        self._requests = requests
        self.host = host.rstrip("/")
        self.model = model
        self._check_connection()

    def _check_connection(self) -> None:
        """
        Vérifie qu'Ollama est en cours d'exécution et que le modèle est disponible.
        Affiche un message d'aide si le modèle n'est pas encore téléchargé.
        """
        try:
            resp = self._requests.get(f"{self.host}/api/tags", timeout=5)
            resp.raise_for_status()

            available_models = [m["name"] for m in resp.json().get("models", [])]
            base_name = self.model.split(":")[0]

            if not any(base_name in m for m in available_models):
                print(
                    f"\nWARNING: Modele '{self.model}' non trouve dans Ollama.\n"
                    f"   Modeles disponibles : {available_models or 'aucun'}\n"
                    f"   -> Telechargez-le avec : ollama pull {self.model}\n"
                )
            else:
                print(f"OK Ollama connecte | Modele : {self.model}")

        except self._requests.ConnectionError:
            raise ConnectionError(
                "\nERROR: Impossible de se connecter a Ollama.\n"
                "   Assurez-vous qu'Ollama est lance :\n"
                "     - Via le terminal : ollama serve\n"
                "     - Ou en ouvrant l'application Ollama.app\n"
            )

    def generate(self, prompt: str, system: str | None, max_tokens: int) -> str:
        """
        Envoie une requête de génération à Ollama via l'API /api/chat.

        Utilise le format messages (chat) plutôt que /api/generate (completion)
        pour un meilleur respect des instructions système.

        Args:
            prompt:     Message utilisateur.
            system:     Instruction système optionnelle.
            max_tokens: Nombre maximum de tokens à générer.

        Returns:
            Texte généré par le modèle.

        Raises:
            requests.HTTPError: Si Ollama retourne une erreur HTTP.
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": config.TEMPERATURE,
                "repeat_penalty": 1.1,   # réduit les répétitions dans les résumés
            },
        }

        resp = self._requests.post(
            f"{self.host}/api/chat",
            json=payload,
            timeout=180,  # Mistral 7B peut être lent sur CPU Intel
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"].strip()


# ─── Backend LM Studio ────────────────────────────────────────────────────────

class _LMStudioBackend:
    """
    Backend LM Studio via son API compatible OpenAI.
    Démarrer le serveur local dans l'interface LM Studio avant utilisation.
    """

    def __init__(self, host: str, model: str):
        import requests
        self._requests = requests
        self.host = host.rstrip("/")
        self.model = model

    def generate(self, prompt: str, system: str | None, max_tokens: int) -> str:
        """
        Envoie une requête à l'endpoint /v1/chat/completions de LM Studio.

        Args:
            prompt:     Message utilisateur.
            system:     Instruction système optionnelle.
            max_tokens: Nombre maximum de tokens.

        Returns:
            Texte généré.
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": config.TEMPERATURE,
        }
        try:
            resp = self._requests.post(
                f"{self.host}/v1/chat/completions",
                json=payload,
                timeout=180,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
        except self._requests.ConnectionError:
            raise ConnectionError(
                "\nERROR: Impossible de se connecter a LM Studio.\n"
                "   Ouvrez LM Studio -> onglet 'Local Server' -> Start Server.\n"
            )


# ─── Backend HuggingFace (déconseillé sur Mac, conservé pour compatibilité) ───

class _HuggingFaceBackend:
    """
    Backend HuggingFace Transformers.
    Déconseillé sur Mac : MPS (Metal) est encore instable avec certains modèles
    et torch représente ~3 Go de dépendances supplémentaires.
    Préférer Ollama sur Mac.
    """

    def __init__(self, model_id, device, load_in_8bit, load_in_4bit, hf_token):
        print("WARNING: HuggingFace sur Mac : MPS peut etre instable. Ollama est recommande.")

        try:
            from transformers import AutoTokenizer, AutoModelForCausalLM
            import torch
        except ImportError:
            raise ImportError(
                "Installez les dépendances : pip install transformers torch accelerate"
            )

        self.tokenizer = AutoTokenizer.from_pretrained(model_id, token=hf_token)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

        self.model = AutoModelForCausalLM.from_pretrained(
            model_id,
            device_map=device,
            torch_dtype=torch.float16,
            token=hf_token,
        )
        self.model.eval()
        self._torch = torch

    def generate(self, prompt: str, system: str | None, max_tokens: int) -> str:
        """Génère une réponse via HuggingFace Transformers."""
        user_content = f"{system}\n\n{prompt}" if system else prompt
        messages = [{"role": "user", "content": user_content}]

        formatted = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(
            formatted, return_tensors="pt", truncation=True, max_length=4096
        ).to(self.model.device)

        input_len = inputs["input_ids"].shape[-1]

        with self._torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                temperature=config.TEMPERATURE,
                do_sample=config.TEMPERATURE > 0,
                pad_token_id=self.tokenizer.eos_token_id,
            )

        generated = output_ids[0][input_len:]
        return self.tokenizer.decode(generated, skip_special_tokens=True).strip()


# ─── Client unifié ────────────────────────────────────────────────────────────

class LLMClient:
    """
    Client LLM unifié - interface identique quel que soit le backend.

    Le backend est sélectionné automatiquement depuis config.py.
    Aucune autre partie du code ne doit être modifiée pour changer de modèle.

    Exemple :
        client = LLMClient()
        texte  = client.ask("Explique l'origine du nom Durand.")
    """

    def __init__(self):
        """Instancie le backend configuré dans config.py."""
        backend = config.LLM_BACKEND.lower()

        if backend == "ollama":
            print(f"🦙 Backend : Ollama + Metal (Mac)  |  Modèle : {config.OLLAMA_MODEL}")
            self._backend = _OllamaBackend(
                host=config.OLLAMA_HOST,
                model=config.OLLAMA_MODEL,
            )

        elif backend == "lmstudio":
            print(f">> Backend : LM Studio  |  Host : {config.LMSTUDIO_HOST}")
            self._backend = _LMStudioBackend(
                host=config.LMSTUDIO_HOST,
                model=config.LMSTUDIO_MODEL,
            )

        elif backend == "huggingface":
            print(f"🤗 Backend : HuggingFace  |  Modèle : {config.HF_MODEL_ID}")
            self._backend = _HuggingFaceBackend(
                model_id=config.HF_MODEL_ID,
                device=config.HF_DEVICE,
                load_in_8bit=config.HF_LOAD_IN_8BIT,
                load_in_4bit=config.HF_LOAD_IN_4BIT,
                hf_token=config.HF_TOKEN,
            )

        else:
            raise ValueError(
                f"Backend inconnu : '{backend}'. "
                "Valeurs acceptées : 'ollama', 'lmstudio', 'huggingface'."
            )

    def ask(
        self,
        prompt: str,
        system: str | None = None,
        max_tokens: int = config.MAX_TOKENS,
    ) -> str:
        """
        Envoie un prompt au LLM local et retourne la réponse texte.

        Args:
            prompt:     Message utilisateur.
            system:     Instruction système optionnelle (rôle, format attendu...).
            max_tokens: Nombre maximum de tokens à générer.

        Returns:
            Réponse textuelle brute du modèle.
        """
        return self._backend.generate(prompt, system, max_tokens)


# Alias pour la compatibilité avec l'ancien nom utilisé dans le projet
ClaudeClient = LLMClient
