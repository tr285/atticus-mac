
"""SIYA Core Orchestration - Main request lifecycle, routing, and coordination."""

import os
import json
import time
import uuid
import threading
import subprocess
import tempfile
import shlex
import re
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from pathlib import Path

from siya.config import (
    DIR, ME, APP, HOME, SHOT, PREFS_FILE, BUDGET, DENIED_COMMANDS,
    RUNNABLE_EXTS, APP_DIRS, TRIGGER_PATTERN, INTERNAL_TASK_MARKERS,
    CATEGORIES, SOURCES, SENSITIVE_PATTERN, ensure_dirs, agent_gate_dir,
    request_file, question_path, private_json, STOP_WORDS
)
from siya.providers import (
    ProviderRegistry, get_registry, create_provider_from_config,
    ModelInfo, Completion, HealthStatus, LocalModelAdapter, AnthropicCompatibleAdapter
)


@dataclass
class RequestContext:
    """Context for a single request/ask."""
    task: str
    request_id: str
    directory: str
    front_app: str = ''
    front_window: str = ''
    screens: List[Dict] = field(default_factory=list)
    selected_text: str = ''
    pointer_data: Optional[Dict] = None
    drawing_data: Optional[Dict] = None
    images: List[str] = field(default_factory=list)
    model: str = ''
    route: str = 'work'
    start_time: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RoutingDecision:
    """Result of model/task routing."""
    model: str
    route: str
    provider: str
    escalated: bool = False
    escalate_reason: str = ''
    fallback_chain: List[str] = field(default_factory=list)


class ModelRouter:
    """Routes requests to appropriate models and providers."""

    def __init__(self, registry: ProviderRegistry):
        self.registry = registry
        self._routing_cache: Dict[str, RoutingDecision] = {}
        self._lock = threading.RLock()

    def route(self, task: str, preferences: Dict[str, Any]) -> RoutingDecision:
        """Determine the best model and provider for a task."""
        # Check cache
        cache_key = f"{task[:100]}:{preferences.get('routing','balanced')}:{preferences.get('model','')}"
        with self._lock:
            if cache_key in self._routing_cache:
                return self._routing_cache[cache_key]

        # Get routing mode
        routing_mode = preferences.get('routing', 'balanced')
        preferred_model = preferences.get('model', '')

        # Analyze task type
        task_type = self._classify_task(task)

        # Select model based on routing mode and task type
        model, route = self._select_model(task_type, routing_mode, preferred_model, preferences)

        # Select provider
        provider = self._select_provider(model, preferences)

        # Build fallback chain
        fallback = self._build_fallback_chain(model, provider, preferences)

        decision = RoutingDecision(
            model=model,
            route=route,
            provider=provider,
            fallback_chain=fallback
        )

        with self._lock:
            self._routing_cache[cache_key] = decision

        return decision

    def _classify_task(self, task: str) -> str:
        """Classify task type for routing."""
        task_lower = task.lower()

        # Show/teach/explain tasks
        if any(kw in task_lower for kw in ['show me', 'teach me', 'explain', 'how do i', 'walk me through', 'guide me', 'break down', 'what am i looking at']):
            return 'show'

        # Easy/fast tasks
        easy_patterns = [
            (r'\b(hi|hey|hello|thanks|thank you|good (morning|night|evening|afternoon)|how are you|what\'?s up|bye)\b', 6),
            (r'\b(what|which|who|whose|where|when|define|how (many|much|far|long|old)|translate|convert|calculate)\b', 12),
            (r'^[\d\s.,+\-*/×÷^()=%]+\s*$', 12),
            (r'\b(open|launch|quit|close|hide|minimi[sz]e)\b', 5),
            (r'\b(play|pause|resume|skip|mute|unmute|next song|previous song)\b', 6),
            (r'\b(turn|switch|set)\b.{0,30}\b(dark mode|light mode|wi-?fi|bluetooth|volume|brightness|do not disturb|night shift)\b', 8),
        ]

        words = len(task_lower.split())
        for pattern, max_words in easy_patterns:
            if words <= max_words and re.search(pattern, task_lower, re.I):
                return 'easy'

        return 'work'

    def _select_model(self, task_type: str, routing_mode: str, preferred: str, prefs: Dict) -> tuple:
        """Select model based on task type and routing mode."""
        # Get configured models
        work_model = prefs.get('agentModel', 'sonnet')
        draw_model = prefs.get('drawModel', 'sonnet')
        main_model = prefs.get('model', 'haiku')

        if routing_mode == 'cheapest':
            return 'haiku', 'easy'
        elif routing_mode == 'capable':
            return work_model if work_model != 'haiku' else 'sonnet', task_type

        # Balanced routing
        if task_type == 'easy':
            return 'haiku', 'easy'
        elif task_type == 'show':
            return 'opus' if draw_model == 'opus' else 'sonnet', 'show'
        else:
            return work_model if work_model != 'haiku' else 'sonnet', 'work'

    def _select_provider(self, model: str, prefs: Dict) -> str:
        """Select provider for a model."""
        # Check for custom server
        if prefs.get('apiBase'):
            return 'custom'

        # Check for local server preference
        if prefs.get('useLocal'):
            return 'local'

        # Check if model is available from a provider with valid config
        # First, check registry for providers that have this model
        provider = self.registry.get_for_model(model)
        if provider:
            # Prefer providers that don't require API keys (mock, local)
            if provider.provider_name in ('mock', 'local'):
                return provider.provider_name
            # For anthropic, check if API key is available
            if provider.provider_name == 'anthropic':
                api_key = os.environ.get('ANTHROPIC_API_KEY', '')
                if api_key:
                    return 'anthropic'
                # No API key, fall through to other providers

        # Check for mock provider as fallback
        mock_provider = self.registry.get('mock')
        if mock_provider and any(m.id == model for m in mock_provider._models_cache):
            return 'mock'

        # Check for local providers
        for name, adapter in self.registry._providers.items():
            if name.startswith('local-') and any(m.id == model for m in adapter._models_cache):
                return name

        # Default to anthropic (will fail gracefully if no key)
        return 'anthropic'

    def _build_fallback_chain(self, model: str, provider: str, prefs: Dict) -> List[str]:
        """Build ordered fallback chain."""
        chain = [provider]

        # Add custom server if not primary
        if prefs.get('apiBase') and provider != 'custom':
            chain.append('custom')

        # Add local servers
        chain.append('local')

        # Add other providers
        for p in self.registry.list_providers():
            if p not in chain:
                chain.append(p)

        return chain


class RequestOrchestrator:
    """Orchestrates the full request lifecycle."""

    def __init__(self):
        self.registry = get_registry()
        self.router = ModelRouter(self.registry)
        self.agents = None  # Set by agent runtime
        self.memory = None  # Set by memory system
        self.tools = None   # Set by tool system
        self.security = None  # Set by security system
        self.ui_bridge = None  # Set by frontend

    def initialize(self):
        """Initialize all subsystems."""
        ensure_dirs()
        self._load_provider_configs()

    def _load_provider_configs(self):
        """Load and register providers from settings."""
        try:
            with open(PREFS_FILE) as f:
                prefs = json.load(f)
        except (OSError, ValueError):
            prefs = {}

        # Register NVIDIA NIM if configured
        if prefs.get('nimApiKey') or prefs.get('nimBaseUrl'):
            nim_config = {
                'type': 'nvidia-nim',
                'nim_api_key': prefs.get('nimApiKey', ''),
                'base_url': prefs.get('nimBaseUrl', 'https://integrate.api.nvidia.com/v1'),
                'organization': prefs.get('nimOrganization', ''),
            }
            adapter = create_provider_from_config(nim_config)
            if adapter:
                self.registry.register('nvidia-nim', adapter)

        # Register custom server
        if prefs.get('apiBase'):
            custom_config = {
                'type': 'anthropic',
                'base_url': prefs['apiBase'],
                'api_key': prefs.get('apiKey', ''),
                'model': prefs.get('apiModel', ''),
            }
            adapter = create_provider_from_config(custom_config)
            if adapter:
                self.registry.register('custom', adapter)

        # Register local servers
        for server in LocalModelAdapter.discover_servers():
            local_config = {
                'type': 'local',
                'server_name': server['name'].lower().replace(' ', '-'),
                'base_url': server['base'],
                'api_key': '',
            }
            adapter = create_provider_from_config(local_config)
            if adapter:
                self.registry.register(f'local-{server["name"].lower()}', adapter)

        # Register default Anthropic (Claude Code)
        self.registry.register('anthropic', AnthropicCompatibleAdapter({
            'base_url': 'https://api.anthropic.com',
            'api_key': os.environ.get('ANTHROPIC_API_KEY', ''),
        }))

        # Register mock provider for testing (always available)
        from siya.providers import MockProvider
        self.registry.register('mock', MockProvider({}))

    def create_request_context(self, task: str, request_id: str = None) -> RequestContext:
        """Create a new request context."""
        request_id = request_id or uuid.uuid4().hex
        directory = os.path.join(DIR, 'asks', request_id)
        os.makedirs(directory, mode=0o700, exist_ok=True)

        # Get front app/window
        front_app, front_window = self._get_front_context()

        # Get screen info
        screens = self._get_screens()

        return RequestContext(
            task=task,
            request_id=request_id,
            directory=directory,
            front_app=front_app,
            front_window=front_window,
            screens=screens,
        )

    def _get_front_context(self) -> tuple:
        """Get frontmost app and window."""
        try:
            app = subprocess.run([APP, '--user-app'], capture_output=True, text=True, timeout=2).stdout.strip()
            if not app:
                app = subprocess.run(['osascript', '-e', 'tell application "System Events" to get name of first process whose frontmost is true'], capture_output=True, text=True, timeout=2).stdout.strip()
        except Exception:
            app = ''

        window = ''
        if app:
            try:
                window = subprocess.run(['osascript', '-e', f'tell application "System Events" to tell process "{app}" to get name of front window'], capture_output=True, text=True, timeout=2).stdout.strip()
            except Exception:
                pass

        return app, window

    def _get_screens(self) -> List[Dict]:
        """Get screen information."""
        try:
            result = subprocess.run([
                'osascript', '-l', 'JavaScript', '-e',
                'ObjC.import("AppKit"); ObjC.bindFunction("CGDisplayIsBuiltin", ["bool", ["unsigned int"]]); '
                'var s=$.NSScreen.screens.js, H=s[0].frame.size.height; '
                'JSON.stringify(s.map(x=>[x.localizedName.js, x.frame.origin.x, H-x.frame.origin.y-x.frame.size.height, x.frame.size.width, x.frame.size.height, $.CGDisplayIsBuiltin(ObjC.unwrap(x.deviceDescription.objectForKey("NSScreenNumber")))]))'
            ], capture_output=True, text=True, timeout=2)
            screens = json.loads(result.stdout)
            return [{
                'name': s[0], 'x': s[1], 'y': s[2], 'width': s[3], 'height': s[4], 'builtin': s[5]
            } for s in screens if isinstance(s, list) and len(s) == 6]
        except Exception:
            return []

    def process_request(self, task: str, request_id: str = None) -> Dict[str, Any]:
        """Process a complete request and return result."""
        context = self.create_request_context(task, request_id)

        # Route to model/provider
        prefs = self._load_prefs()
        routing = self.router.route(task, prefs)
        context.model = routing.model
        context.route = routing.route

        # Check for instant/fast commands
        if prefs.get('instant', True) and self._is_instant_command(task):
            result = self._execute_instant(task, context)
            self._log_turn(context, result, 'instant')
            return result

        # Build prompt with context
        prompt = self._build_prompt(task, context, prefs)

        # Execute with provider
        result = self._execute_with_provider(prompt, context, routing)

        # Handle escalation/fallback
        if not result.get('success') and routing.fallback_chain:
            result = self._try_fallback(prompt, context, routing)

        # Post-process
        result = self._post_process(result, context, task)

        # Log turn
        self._log_turn(context, result, routing.provider)

        return result

    def _is_instant_command(self, task: str) -> bool:
        """Check if task is an instant command."""
        # This would check against known instant commands
        # For now, delegate to existing fast() logic
        return False

    def _execute_instant(self, task: str, context: RequestContext) -> Dict[str, Any]:
        """Execute an instant command."""
        # Placeholder - would call existing fast() logic
        return {'success': False, 'reply': '', 'model': 'instant'}

    def _build_prompt(self, task: str, context: RequestContext, prefs: Dict) -> str:
        """Build the full prompt for the model."""
        parts = []

        # System context
        parts.append(f"Front app: {context.front_app}. Front window: {context.front_window or '?'}.")

        # Screen info
        if context.screens:
            screen_desc = '; '.join(
                f'"{s["name"]}" ({"laptop" if s["builtin"] else "monitor"}, {s["width"]}x{s["height"]})'
                for s in context.screens
            )
            parts.append(f"Screens: {screen_desc}.")

        # Time
        parts.append(f"Now: {time.strftime('%a %b %d %Y %I:%M %p')}.")

        # Memory/rules
        if self.memory:
            rules = self.memory.get_relevant_rules(task)
            if rules:
                parts.append(f"Memory:\n{rules}")

        # Task
        parts.append(f"Task: {task}")

        return '\n'.join(parts)

    def _execute_with_provider(self, prompt: str, context: RequestContext, routing: RoutingDecision) -> Dict[str, Any]:
        """Execute prompt with selected provider."""
        provider = self.registry.get(routing.provider)
        if not provider:
            return {'success': False, 'error': f'Provider {routing.provider} not available'}

        try:
            # This would be async in production
            import asyncio
            completion = asyncio.run(provider.chat_completion(
                messages=[{'role': 'user', 'content': prompt}],
                model=routing.model,
            ))

            return {
                'success': True,
                'reply': completion.text,
                'model': routing.model,
                'provider': routing.provider,
                'usage': completion.usage,
                'cost': completion.cost_usd,
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _try_fallback(self, prompt: str, context: RequestContext, routing: RoutingDecision) -> Dict[str, Any]:
        """Try fallback providers."""
        for fallback_provider in routing.fallback_chain[1:]:  # Skip primary
            provider = self.registry.get(fallback_provider)
            if not provider:
                continue

            # Check health
            health = provider._health
            if health and not health.healthy:
                continue

            try:
                import asyncio
                completion = asyncio.run(provider.chat_completion(
                    messages=[{'role': 'user', 'content': prompt}],
                    model=context.model,
                ))
                return {
                    'success': True,
                    'reply': completion.text,
                    'model': context.model,
                    'provider': fallback_provider,
                    'fallback': True,
                    'usage': completion.usage,
                    'cost': completion.cost_usd,
                }
            except Exception:
                continue

        return {'success': False, 'error': 'All providers failed'}

    def _post_process(self, result: Dict, context: RequestContext, original_task: str) -> Dict:
        """Post-process result (extract triggers, handle tools, etc.)."""
        reply = result.get('reply', '')

        # Handle special triggers
        if '[sonnet]' in reply or '[explain]' in reply:
            result['escalate'] = True
            result['escalate_reason'] = 'model_requested'

        # Clean triggers from reply
        reply = TRIGGER_PATTERN.sub('', reply).strip()
        result['reply'] = reply

        return result

    def _log_turn(self, context: RequestContext, result: Dict, provider: str):
        """Log the turn to history."""
        log_entry = {
            'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'task': context.task,
            'reply': result.get('reply', ''),
            'model': context.model,
            'provider': provider,
            'route': context.route,
            'success': result.get('success', False),
            'cost': result.get('cost', 0),
            'usage': result.get('usage', {}),
            'duration': time.time() - context.start_time,
        }

        try:
            with open(LOG_FILE, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
        except Exception:
            pass

    def _load_prefs(self) -> Dict:
        """Load preferences from settings file."""
        try:
            with open(PREFS_FILE) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}


# Global orchestrator instance
_orchestrator: Optional[RequestOrchestrator] = None


def get_orchestrator() -> RequestOrchestrator:
    """Get the global request orchestrator."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = RequestOrchestrator()
        _orchestrator.initialize()
    return _orchestrator


import time  # noqa: E402