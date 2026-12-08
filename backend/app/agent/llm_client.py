import json
import os
from typing import Any
import httpx
from dotenv import load_dotenv

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "15"))


class GeminiLLMClient:
    """
    Cliente ligero para la API REST de Google Gemini con timeout explícito
    y soporte para salidas JSON y Tool Use (functionDeclarations).
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ):
        raw_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.api_key = raw_key.strip()
        if self.api_key == "tu_api_key_de_gemini_aqui":
            self.api_key = ""
        self.model = (model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
        self.timeout_seconds = float(
            timeout_seconds if timeout_seconds is not None else DEFAULT_LLM_TIMEOUT
        )

    def is_configured(self) -> bool:
        """Indica si existe una API key válida configurada para llamar a Gemini."""
        return bool(self.api_key)

    def _endpoint(self) -> str:
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Ejecuta la petición HTTP a Gemini respetando el timeout configurado."""
        with httpx.Client(timeout=httpx.Timeout(self.timeout_seconds)) as client:
            response = client.post(
                self._endpoint(),
                params={"key": self.api_key},
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        """Solicita una respuesta estructurada en JSON; devuelve None si no hay clave o falla."""
        if not self.is_configured():
            return None

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        data = self._post(payload)
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        return json.loads(text)

    def generate_text(self, system_prompt: str, user_prompt: str) -> str | None:
        """Genera una respuesta en texto natural usando Gemini."""
        if not self.is_configured():
            return None

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.3},
        }
        data = self._post(payload)
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()

    def generate_with_tools(
        self,
        system_prompt: str,
        contents: list[dict[str, Any]],
        tool_declarations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Ejecuta un turno de Gemini con Tool Use (functionDeclarations).
        Devuelve {'type': 'function_calls', 'calls': [...], 'model_parts': [...]}
        o {'type': 'text', 'text': '...'}.
        """
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "tools": [{"functionDeclarations": tool_declarations}],
            "generationConfig": {"temperature": 0.2},
        }
        data = self._post(payload)
        parts = data["candidates"][0]["content"]["parts"]
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if calls:
            return {"type": "function_calls", "calls": calls, "model_parts": parts}
        text = "".join(p.get("text", "") for p in parts).strip()
        return {"type": "text", "text": text, "model_parts": parts}
