import os
import json
import yaml
# import requests  # Not needed – Ollama uses aiohttp
from pathlib import Path
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None
ServerError = Exception
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent.parent
MODELS_JSON = ROOT / "config" / "models.json"
PROFILE_YAML = ROOT / "config" / "profiles.yaml"

class ModelManager:
    def __init__(self):
        self.config = json.loads(MODELS_JSON.read_text())
        self.profile = yaml.safe_load(PROFILE_YAML.read_text())

        self.text_model_key = self.profile["llm"]["text_generation"]
        self.model_info = self.config["models"][self.text_model_key]
        self.model_type = self.model_info["type"]

        # [Ok] Gemini initialization with new library
        # [Ok] Gemini initialization with new google-genai library
        if self.model_type == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
            if genai:
                self.client = genai.Client(api_key=api_key)
                self.model_name = self.model_info["model"]
            else:
                raise ImportError("google-genai package not found")

    async def generate_text(self, prompt: str) -> str:
        if self.model_type == "gemini":
            return self._gemini_generate(prompt)

        elif self.model_type == "ollama":
            return await self._ollama_generate(prompt)

        raise NotImplementedError(f"Unsupported model type: {self.model_type}")

    def _gemini_generate(self, prompt: str) -> str:
        """Synchronous Gemini generation using google-genai."""
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            return response.text.strip()

        except ServerError as e:
            # [Ok] FIXED: Raise the exception instead of returning it
            raise e
        except Exception as e:
            # [Ok] Handle other potential errors
            raise RuntimeError(f"Gemini generation failed: {str(e)}")

    async def _ollama_generate(self, prompt: str) -> str:
        try:
            # [Ok] Use aiohttp for truly async requests
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.model_info["url"]["generate"],
                    json={"model": self.model_info["model"], "prompt": prompt, "stream": False}
                ) as response:
                    response.raise_for_status()
                    result = await response.json()
                    return result["response"].strip()
        except Exception as e:
            raise RuntimeError(f"Ollama generation failed: {str(e)}")
