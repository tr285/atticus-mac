"""SIYA Provider Abstraction - Base classes and registry for AI providers."""

import abc
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
from concurrent.futures import ThreadPoolExecutor

from siya.config import (
    LOCAL_SERVERS, CODEX_TIERS, CODEX_EFFORTS, CODEX_HOME, SYSTEM_BIN,
    APP, ME, HOME, DIR, PREFS_FILE, POSTHOG_KEY, private_json
)


@dataclass
class ModelInfo:
    """Information about a model."""
    id: str
    name: str
    provider: str
    capabilities: Dict[str, Any] = field(default_factory=dict)
    modalities: List[str] = field(default_factory=list)
    context_window: int = 0
    max_output_tokens: int = 0
    pricing: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelCapabilities:
    """Model capability flags."""
    chat: bool = True
    vision: bool = False
    tools: bool = False
    streaming: bool = False
    reasoning: bool = False
    json_mode: bool = False
    parallel_tools: bool = False


@dataclass
class HealthStatus:
    """Provider health status."""
    healthy: bool
    latency_ms: float = 0
    error: str = ''
    last_check: float = 0
    model_count: int = 0


@dataclass
class Completion:
    """Model completion response."""
    text: str
    model: str
    usage: Dict[str, int] = field(default_factory=dict)
    cost_usd: float = 0
    finish_reason: str = 'stop'
    metadata: Dict[str, Any] = field(default_factory=dict)


class ProviderAdapter(abc.ABC):
    """Abstract base class for AI provider adapters."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._models_cache: List[ModelInfo] = []
        self._cache_time = 0
        self._cache_ttl = 300  # 5 minutes
        self._health: Optional[HealthStatus] = None
        self._lock = threading.RLock()

    @property
    @abc.abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        pass

    @property
    @abc.abstractmethod
    def base_url(self) -> str:
        """Base API URL."""
        pass

    @abc.abstractmethod
    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        """Send a chat completion request."""
        pass

    @abc.abstractmethod
    async def list_models(self) -> List[ModelInfo]:
        """List available models."""
        pass

    async def health_check(self) -> HealthStatus:
        """Check provider health."""
        with self._lock:
            if self._health and time.time() - self._health.last_check < 60:
                return self._health

            start = time.time()
            try:
                models = await self.list_models()
                self._health = HealthStatus(
                    healthy=True,
                    latency_ms=(time.time() - start) * 1000,
                    model_count=len(models),
                    last_check=time.time()
                )
            except Exception as e:
                self._health = HealthStatus(
                    healthy=False,
                    error=str(e),
                    last_check=time.time()
                )
            return self._health

    def get_model_capabilities(self, model_id: str) -> ModelCapabilities:
        """Get capabilities for a specific model."""
        models = {m.id: m for m in self._models_cache} if self._models_cache else {}
        model = models.get(model_id)
        if model and model.capabilities:
            caps = ModelCapabilities()
            for k, v in model.capabilities.items():
                if hasattr(caps, k):
                    setattr(caps, k, v)
            return caps
        return ModelCapabilities()

    def _cache_models(self, models: List[ModelInfo]):
        with self._lock:
            self._models_cache = models
            self._cache_time = time.time()

    def _get_cached_models(self) -> Optional[List[ModelInfo]]:
        with self._lock:
            if self._models_cache and time.time() - self._cache_time < self._cache_ttl:
                return self._models_cache
            return None


class AnthropicCompatibleAdapter(ProviderAdapter):
    """Base adapter for Anthropic-compatible APIs (Claude, custom servers, local)."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get('api_key', '')
        self.default_model = config.get('model', '')

    @property
    def provider_name(self) -> str:
        return 'anthropic-compatible'

    @property
    def base_url(self) -> str:
        return self.config.get('base_url', '').rstrip('/')

    def _headers(self) -> Dict[str, str]:
        return {
            'Authorization': f'Bearer {self.api_key}',
            'x-api-key': self.api_key,
            'anthropic-version': '2023-06-01',
            'content-type': 'application/json',
        }

    async def list_models(self) -> List[ModelInfo]:
        cached = self._get_cached_models()
        if cached:
            return cached

        urls = []
        base = self.base_url
        if base:
            urls.append(base + '/v1/models')
            # Some servers have models at root
            parsed = urllib.parse.urlparse(base)
            root = f'{parsed.scheme}://{parsed.netloc}'
            urls.append(root + '/v1/models')
            urls.append(root + '/models')

        for url in urls:
            try:
                req = urllib.request.Request(url, headers=self._headers())
                response = urllib.request.urlopen(req, timeout=10)
                data = json.load(response)
                models = []
                for m in data.get('data', []):
                    if isinstance(m, dict) and m.get('id'):
                        models.append(ModelInfo(
                            id=m['id'],
                            name=m.get('display_name', m['id']),
                            provider=self.provider_name,
                            capabilities=m.get('capabilities', {}),
                            modalities=m.get('input_modalities', []),
                            context_window=m.get('context_window', 0),
                            max_output_tokens=m.get('max_output_tokens', 0),
                        ))
                if models:
                    self._cache_models(models)
                    return models
            except Exception:
                continue
        return []

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        url = f'{self.base_url}/v1/messages'
        payload = {
            'model': model or self.default_model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'stream': stream,
        }
        if tools:
            payload['tools'] = tools

        # This is a sync implementation for now; async would use aiohttp
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers=self._headers(),
            method='POST'
        )
        response = urllib.request.urlopen(req, timeout=120)
        data = json.load(response)

        usage = data.get('usage', {})
        input_tokens = usage.get('input_tokens', 0)
        output_tokens = usage.get('output_tokens', 0)

        return Completion(
            text=data.get('content', [{}])[0].get('text', ''),
            model=model,
            usage={'input': input_tokens, 'output': output_tokens},
            finish_reason=data.get('stop_reason', 'stop'),
        )


class OpenAICompatibleAdapter(ProviderAdapter):
    """Base adapter for OpenAI-compatible APIs."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get('api_key', '')

    @property
    def provider_name(self) -> str:
        return 'openai-compatible'

    @property
    def base_url(self) -> str:
        return self.config.get('base_url', '').rstrip('/')

    def _headers(self) -> Dict[str, str]:
        return {
            'Authorization': f'Bearer {self.api_key}',
            'content-type': 'application/json',
        }

    async def list_models(self) -> List[ModelInfo]:
        cached = self._get_cached_models()
        if cached:
            return cached

        try:
            url = f'{self.base_url}/v1/models'
            req = urllib.request.Request(url, headers=self._headers())
            response = urllib.request.urlopen(req, timeout=10)
            data = json.load(response)
            models = []
            for m in data.get('data', []):
                if isinstance(m, dict) and m.get('id'):
                    models.append(ModelInfo(
                        id=m['id'],
                        name=m.get('id', ''),
                        provider=self.provider_name,
                        capabilities={},
                    ))
            if models:
                self._cache_models(models)
                return models
        except Exception:
            pass
        return []

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        url = f'{self.base_url}/v1/chat/completions'
        payload = {
            'model': model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'stream': stream,
        }
        if tools:
            payload['tools'] = tools

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers=self._headers(),
            method='POST'
        )
        response = urllib.request.urlopen(req, timeout=120)
        data = json.load(response)

        choice = data.get('choices', [{}])[0]
        usage = data.get('usage', {})

        return Completion(
            text=choice.get('message', {}).get('content', ''),
            model=model,
            usage={
                'input': usage.get('prompt_tokens', 0),
                'output': usage.get('completion_tokens', 0),
            },
            finish_reason=choice.get('finish_reason', 'stop'),
        )


class NVIDIANIMAdapter(AnthropicCompatibleAdapter):
    """NVIDIA NIM provider adapter - first-class provider for SIYA."""

    def __init__(self, config: Dict[str, Any]):
        # NIM uses OpenAI-compatible API but with Anthropic-style auth
        super().__init__(config)
        self.api_key = config.get('nim_api_key', config.get('api_key', ''))
        self.organization = config.get('organization', '')

    @property
    def provider_name(self) -> str:
        return 'nvidia-nim'

    @property
    def base_url(self) -> str:
        return self.config.get('base_url', 'https://integrate.api.nvidia.com/v1').rstrip('/')

    def _headers(self) -> Dict[str, str]:
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'content-type': 'application/json',
        }
        if self.organization:
            headers['NVIDIA-Organization'] = self.organization
        return headers

    async def list_models(self) -> List[ModelInfo]:
        cached = self._get_cached_models()
        if cached:
            return cached

        try:
            url = f'{self.base_url}/models'
            req = urllib.request.Request(url, headers=self._headers())
            response = urllib.request.urlopen(req, timeout=10)
            data = json.load(response)
            models = []
            for m in data.get('data', []):
                if isinstance(m, dict) and m.get('id'):
                    # NIM models have specific capability fields
                    caps = {}
                    if m.get('supports_vision'):
                        caps['vision'] = True
                    if m.get('supports_tools'):
                        caps['tools'] = True
                    if m.get('supports_streaming'):
                        caps['streaming'] = True
                    if m.get('supports_reasoning'):
                        caps['reasoning'] = True
                    models.append(ModelInfo(
                        id=m['id'],
                        name=m.get('name', m['id']),
                        provider=self.provider_name,
                        capabilities=caps,
                        modalities=['text'] + (['image'] if m.get('supports_vision') else []),
                        context_window=m.get('context_length', 0),
                        max_output_tokens=m.get('max_output_tokens', 0),
                        metadata={'model_type': m.get('model_type', ''), 'owner': m.get('owner', '')}
                    ))
            if models:
                self._cache_models(models)
                return models
        except Exception as e:
            print(f"NIM list_models error: {e}", file=sys.stderr)
        return []

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        # NIM uses OpenAI-compatible chat completions endpoint
        url = f'{self.base_url}/chat/completions'
        payload = {
            'model': model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'stream': stream,
        }
        if tools:
            payload['tools'] = tools

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers=self._headers(),
            method='POST'
        )
        response = urllib.request.urlopen(req, timeout=120)
        data = json.load(response)

        choice = data.get('choices', [{}])[0]
        usage = data.get('usage', {})

        # Estimate cost (NIM pricing varies by model)
        cost = self._estimate_cost(model, usage.get('prompt_tokens', 0), usage.get('completion_tokens', 0))

        return Completion(
            text=choice.get('message', {}).get('content', ''),
            model=model,
            usage={
                'input': usage.get('prompt_tokens', 0),
                'output': usage.get('completion_tokens', 0),
            },
            cost_usd=cost,
            finish_reason=choice.get('finish_reason', 'stop'),
        )

    def _estimate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Rough cost estimation for NIM models."""
        # Placeholder - actual pricing varies
        pricing = {
            'nemotron-3-ultra': (0.0001, 0.0003),
            'nemotron-3-8b': (0.00001, 0.00003),
            'llama-3.1-70b': (0.0001, 0.0003),
            'llama-3.1-8b': (0.00001, 0.00003),
        }
        for key, (in_cost, out_cost) in pricing.items():
            if key in model.lower():
                return (input_tokens / 1000) * in_cost + (output_tokens / 1000) * out_cost
        return 0.0


class CodexAdapter(ProviderAdapter):
    """Codex CLI provider adapter."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.codex_home = config.get('codex_home', CODEX_HOME())

    @property
    def provider_name(self) -> str:
        return 'codex'

    @property
    def base_url(self) -> str:
        return 'local'

    def _codex_models_cache(self) -> List[ModelInfo]:
        try:
            with open(os.path.join(self.codex_home, 'models_cache.json')) as f:
                data = json.load(f)
            models = []
            for m in data.get('models', []):
                if isinstance(m, dict) and m.get('slug'):
                    efforts = []
                    for level in m.get('supported_reasoning_levels', []):
                        if isinstance(level, dict) and level.get('effort'):
                            efforts.append(level['effort'])
                    models.append(ModelInfo(
                        id=m['slug'],
                        name=m.get('display_name', m['slug']),
                        provider='codex',
                        capabilities={'reasoning': True, 'tools': True},
                        modalities=['text', 'image'] if 'image' in m.get('input_modalities', []) else ['text'],
                        metadata={'efforts': efforts, 'priority': m.get('priority', 999)}
                    ))
            return models
        except Exception:
            return []

    async def list_models(self) -> List[ModelInfo]:
        cached = self._get_cached_models()
        if cached:
            return cached
        models = self._codex_models_cache()
        if models:
            self._cache_models(models)
        return models

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        # Codex runs via CLI, not direct API
        # This would invoke the codex CLI and parse output
        # For now, return a placeholder
        raise NotImplementedError("Codex uses CLI execution, not direct API")


class LocalModelAdapter(OpenAICompatibleAdapter):
    """Local model server adapter (Ollama, LM Studio, llama.cpp, vLLM)."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.server_name = config.get('server_name', 'local')

    @property
    def provider_name(self) -> str:
        return f'local-{self.server_name}'

    @staticmethod
    def discover_servers() -> List[Dict[str, Any]]:
        """Discover running local servers."""
        def probe(server):
            name, base, address = server
            try:
                result = subprocess.run(
                    ['/usr/bin/curl', '-q', '--silent', '--fail', '--noproxy', '*',
                     '--max-time', '0.5', '--max-filesize', '1048576', address + '/v1/models'],
                    capture_output=True, timeout=1
                )
                if result.returncode == 0:
                    data = json.loads(result.stdout)
                    models = [m['id'] for m in data.get('data', []) if isinstance(m, dict) and m.get('id')]
                    if models:
                        return {'name': name, 'base': base, 'models': models}
            except Exception:
                pass
            return None

        with ThreadPoolExecutor(max_workers=len(LOCAL_SERVERS)) as pool:
            return [r for r in pool.map(probe, LOCAL_SERVERS) if r]


class ProviderRegistry:
    """Central registry for all AI providers."""

    def __init__(self):
        self._providers: Dict[str, ProviderAdapter] = {}
        self._default_provider: Optional[str] = None
        self._model_to_provider: Dict[str, str] = {}
        self._lock = threading.RLock()

    def register(self, name: str, adapter: ProviderAdapter, set_default: bool = False):
        """Register a provider adapter."""
        with self._lock:
            self._providers[name] = adapter
            if set_default or not self._default_provider:
                self._default_provider = name
            # Update model index
            for model in adapter._models_cache:
                self._model_to_provider[model.id] = name

    def unregister(self, name: str):
        """Unregister a provider."""
        with self._lock:
            if name in self._providers:
                adapter = self._providers.pop(name)
                for model in adapter._models_cache:
                    self._model_to_provider.pop(model.id, None)
                if self._default_provider == name:
                    self._default_provider = next(iter(self._providers.keys()), None)

    def get(self, name: str) -> Optional[ProviderAdapter]:
        """Get a provider by name."""
        with self._lock:
            return self._providers.get(name)

    def get_for_model(self, model: str) -> Optional[ProviderAdapter]:
        """Get the provider that serves a specific model."""
        with self._lock:
            provider_name = self._model_to_provider.get(model)
            if provider_name:
                return self._providers.get(provider_name)
            # Fallback: check all providers
            for name, adapter in self._providers.items():
                if any(m.id == model for m in adapter._models_cache):
                    return adapter
            return None

    def list_models(self) -> List[ModelInfo]:
        """List all models from all providers."""
        with self._lock:
            all_models = []
            for adapter in self._providers.values():
                all_models.extend(adapter._models_cache)
            return all_models

    def list_providers(self) -> List[str]:
        """List registered provider names."""
        with self._lock:
            return list(self._providers.keys())

    @property
    def default_provider(self) -> Optional[str]:
        with self._lock:
            return self._default_provider

    async def refresh_all(self):
        """Refresh model lists from all providers."""
        with self._lock:
            for name, adapter in self._providers.items():
                try:
                    models = await adapter.list_models()
                    for model in models:
                        self._model_to_provider[model.id] = name
                except Exception as e:
                    print(f"Failed to refresh {name}: {e}", file=sys.stderr)

    def get_fallback_chain(self, preferred: List[str] = None) -> List[ProviderAdapter]:
        """Get ordered fallback chain."""
        with self._lock:
            chain = []
            if preferred:
                for name in preferred:
                    if name in self._providers:
                        chain.append(self._providers[name])
            # Add remaining healthy providers
            for name, adapter in self._providers.items():
                if adapter not in chain:
                    health = adapter._health
                    if health is None or health.healthy:
                        chain.append(adapter)
            return chain


# Global registry instance
_registry: Optional[ProviderRegistry] = None


def get_registry() -> ProviderRegistry:
    """Get the global provider registry."""
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
    return _registry


class MockProvider(ProviderAdapter):
    """Mock provider for testing without API keys."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self._models = [
            ModelInfo(id='haiku', name='Mock Haiku', provider='mock', capabilities={'chat': True}, modalities=['text']),
            ModelInfo(id='sonnet', name='Mock Sonnet', provider='mock', capabilities={'chat': True, 'reasoning': True}, modalities=['text']),
            ModelInfo(id='opus', name='Mock Opus', provider='mock', capabilities={'chat': True, 'reasoning': True}, modalities=['text', 'image']),
        ]
        # Pre-populate cache so get_for_model works immediately
        self._cache_models(self._models)

    @property
    def provider_name(self) -> str:
        return 'mock'

    @property
    def base_url(self) -> str:
        return 'mock://local'

    async def list_models(self) -> List[ModelInfo]:
        self._cache_models(self._models)
        return self._models

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Completion:
        # Return a canned response based on the last user message
        last_msg = messages[-1] if messages else {}
        content = last_msg.get('content', '')

        if 'what' in content.lower() and ('2+2' in content or '2 + 2' in content):
            reply = "2 + 2 = 4"
        elif 'open' in content.lower() and 'note' in content.lower():
            reply = "Opened Notes."
        elif 'explain' in content.lower():
            reply = "Here's an explanation: This is a mock response for testing."
        elif 'write' in content.lower() and ('script' in content.lower() or 'code' in content.lower()):
            reply = "Here's a Python script:\n```python\nprint('Hello, World!')\n```"
        else:
            reply = f"Mock response to: {content[:100]}"

        return Completion(
            text=reply,
            model=model,
            usage={'input': 100, 'output': 50},
            cost_usd=0.0,
            finish_reason='stop',
        )


def create_provider_from_config(config: Dict[str, Any]) -> Optional[ProviderAdapter]:
    """Factory function to create provider from config dict."""
    provider_type = config.get('type', '').lower()

    if provider_type == 'nvidia-nim':
        return NVIDIANIMAdapter(config)
    elif provider_type == 'anthropic':
        return AnthropicCompatibleAdapter(config)
    elif provider_type == 'openai':
        return OpenAICompatibleAdapter(config)
    elif provider_type == 'codex':
        return CodexAdapter(config)
    elif provider_type == 'local':
        return LocalModelAdapter(config)
    elif 'base_url' in config and config.get('base_url', '').startswith(('http://localhost', 'http://127.0.0.1')):
        return LocalModelAdapter(config)
    elif 'base_url' in config:
        return AnthropicCompatibleAdapter(config)

    return None


import sys  # noqa: E402