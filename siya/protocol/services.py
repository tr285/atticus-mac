"""SIYA JSON-RPC Protocol - Service implementations connecting to SIYA modules."""

from typing import Dict, Any, Optional
from .server import ServiceStatus
from .events import ProtocolEventEmitter
from .messages import JSONRPCError, ErrorCode


def create_service_initializer(event_emitter: ProtocolEventEmitter) -> callable:
    """Create service initializer that connects to actual SIYA modules."""

    def initialize_services() -> Dict[str, ServiceStatus]:
        services = {}

        # Assistant service (RequestOrchestrator)
        try:
            from siya.core.orchestrator import get_orchestrator
            orchestrator = get_orchestrator()
            # Mark as ready if orchestrator initializes successfully
            orchestrator.initialize()
            services["assistant"] = ServiceStatus("assistant", ready=True)
        except Exception as e:
            services["assistant"] = ServiceStatus("assistant", ready=False, error=str(e))

        # Memory service
        try:
            from siya.memory import get_memory
            memory = get_memory()
            # Test basic functionality
            _ = memory.profile.get_profile()
            services["memory"] = ServiceStatus("memory", ready=True)
        except Exception as e:
            services["memory"] = ServiceStatus("memory", ready=False, error=str(e))

        # Providers service
        try:
            from siya.providers import get_registry
            registry = get_registry()
            # Registry initializes lazily
            services["providers"] = ServiceStatus("providers", ready=True)
        except Exception as e:
            services["providers"] = ServiceStatus("providers", ready=False, error=str(e))

        # Agents service
        try:
            from siya.agents.runtime import get_agent_runtime
            runtime = get_agent_runtime()
            # Set up event forwarding
            original_emit = runtime.emit
            def enhanced_emit(event):
                original_emit(event)
                _forward_agent_event(event_emitter, event)
            runtime.emit = enhanced_emit
            services["agents"] = ServiceStatus("agents", ready=True)
        except Exception as e:
            services["agents"] = ServiceStatus("agents", ready=False, error=str(e))

        return services

    return initialize_services


def _forward_agent_event(event_emitter: ProtocolEventEmitter, event: Dict):
    """Forward agent runtime events to protocol notifications."""
    event_type = event.get("event")
    agent = event.get("agent", {})

    task_id = agent.get("id")
    if not task_id:
        return

    if event_type == "offer":
        event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_CREATED, task_id,
            title=agent.get("title", ""),
            brief=agent.get("brief", ""),
            status="offered",
            created=agent.get("created")
        )
    elif event_type == "state":
        status = agent.get("status")
        if status == "running":
            event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_STARTED, task_id,
                step=agent.get("step", ""),
                started=agent.get("started")
            )
        elif status == "done":
            event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_COMPLETED, task_id,
                summary=agent.get("summary", ""),
                changes=agent.get("changes", ""),
                links=agent.get("links", []),
                cost=agent.get("cost", 0),
                learned=agent.get("learned", "")
            )
        elif status == "failed":
            event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_FAILED, task_id,
                error=agent.get("step", "Unknown error"),
                step=agent.get("step", ""),
                cost=agent.get("cost", 0),
                recoverable=True
            )
        elif status == "stopped":
            event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_CANCELLED, task_id,
                reason="user_requested"
            )
        elif status == "needs-you":
            question = agent.get("question")
            if question:
                event_emitter.emit_agent_event(ProtocolEventEmitter.AGENT_APPROVAL_REQUIRED, task_id,
                    question_id=question.get("_a", ""),
                    type=question.get("need", "permission"),
                    prompt=question.get("q", ""),
                    command=question.get("cmd", ""),
                    options=question.get("options", [])
                )
    elif event_type == "text":
        # Stream text from agent
        event_emitter.emit_assistant_response(
            request_id=task_id,
            content=event.get("text", ""),
            msg_type="text",
            is_final=False
        )


# Method implementations for each service

def create_assistant_methods(event_emitter: ProtocolEventEmitter):
    """Create assistant method handlers."""

    def ask(params: Dict) -> Dict:
        from siya.core.orchestrator import get_orchestrator
        orchestrator = get_orchestrator()

        task = params.get("task", "")
        request_id = params.get("request_id", "")
        context = params.get("context", {})
        options = params.get("options", {})

        if not task:
            raise JSONRPCError.from_code(ErrorCode.INVALID_PARAMS, "task is required")

        # Build request context from params
        # This would need orchestrator integration
        # For now, return accepted status
        return {
            "request_id": request_id,
            "status": "accepted",
            "stream": options.get("stream", True)
        }

    def cancel(params: Dict) -> Dict:
        request_id = params.get("request_id")
        # Cancellation handled via cancellation registry
        return {"cancelled": True, "request_id": request_id}

    return {
        "assistant.ask": ask,
    }


def create_agent_methods(event_emitter: ProtocolEventEmitter):
    """Create agent method handlers."""

    def create(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        brief = {
            "brief": params.get("brief", ""),
            "title": params.get("title", ""),
            "context": params.get("context", ""),
            "connectors": params.get("connectors", []),
            "destination": params.get("destination", ""),
            "model": params.get("model", ""),
            "focus": params.get("focus", False),
            "folder": params.get("folder", ""),
            "files": params.get("files", [])
        }

        task = runtime.prepare(brief)
        # Start the task
        runtime.start(task.id)

        return {"task_id": task.id, "status": "offered"}

    def list_tasks(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        status_filter = params.get("status", "all")
        limit = params.get("limit", 50)
        offset = params.get("offset", 0)

        tasks = []
        for task in runtime.tasks.values():
            if status_filter != "all" and task.status.value != status_filter:
                continue
            tasks.append({
                "id": task.id,
                "title": task.title,
                "brief": task.brief,
                "status": task.status.value,
                "step": task.step,
                "created": task.created,
                "started": getattr(task, 'started', None),
                "cost": task.cost,
                "model": task.model,
                "progress": task.completed / len(task.plan) if task.plan else 0
            })

        # Sort by created desc
        tasks.sort(key=lambda t: t["created"], reverse=True)

        return {
            "tasks": tasks[offset:offset+limit],
            "total": len(tasks)
        }

    def get_task(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        task_id = params.get("task_id")
        task = runtime.tasks.get(task_id)
        if not task:
            raise JSONRPCError.from_code(ErrorCode.AGENT_NOT_FOUND, f"Agent not found: {task_id}")

        return {
            "id": task.id,
            "title": task.title,
            "brief": task.brief,
            "context": task.context,
            "status": task.status.value,
            "step": task.step,
            "steps": task.steps,
            "timeline": task.timeline,
            "created": task.created,
            "started": getattr(task, 'started', None),
            "cost": task.cost,
            "model": task.model,
            "plan": task.plan,
            "completed": task.completed,
            "sources": task.sources,
            "made": task.made,
            "result": task.result,
            "question": task.question
        }

    def cancel_task(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        task_id = params.get("task_id")
        runtime.cancel(task_id)
        return {"cancelled": True, "task_id": task_id}

    def resume_task(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        task_id = params.get("task_id")
        input_text = params.get("input", "")
        evidence = params.get("evidence", "")

        runtime.start(task_id, text=input_text, evidence=evidence)
        return {"resumed": True, "task_id": task_id, "status": "running"}

    def answer_question(params: Dict) -> Dict:
        from siya.agents.runtime import get_agent_runtime
        runtime = get_agent_runtime()

        task_id = params.get("task_id")
        question_id = params.get("question_id")
        answer = params.get("answer", "")
        option_index = params.get("option_index")

        # Write answer to question file
        from siya.config import question_path
        qpath = question_path(runtime.tasks[task_id].directory)
        import json
        with open(qpath + '.tmp', 'w') as f:
            if option_index is not None:
                f.write(str(option_index))
            else:
                f.write('y' if answer.lower() in ('allow', 'yes', 'y', 'true') else 'n')
        import os
        os.rename(qpath + '.tmp', qpath)

        return {"answered": True, "task_id": task_id}

    return {
        "agent.create": create,
        "agent.list": list_tasks,
        "agent.get": get_task,
        "agent.resume": resume_task,
        "agent.answer": answer_question,
    }


def create_memory_methods():
    """Create memory method handlers."""

    def search(params: Dict) -> Dict:
        from siya.memory import get_memory
        memory = get_memory()

        query = params.get("query", "")
        types = params.get("types", ["profile", "rules", "workflows"])
        limit = params.get("limit", 20)

        results = []

        if "profile" in types:
            profile_results = memory.profile.find(query)
            for line in profile_results.split('\n'):
                if line.strip() and not line.startswith('Rules:'):
                    results.append({"type": "profile", "content": line.strip()})

        if "rules" in types:
            rules = memory.rules.get_rules()
            words = set(query.lower().split())
            for rule in rules:
                if words & set(rule.lower().split()):
                    results.append({"type": "rule", "content": rule})

        if "workflows" in types:
            workflow = memory.workflows.get(query)
            if workflow:
                results.append({"type": "workflow", "content": workflow})

        return {"results": results[:limit]}

    def add_fact(params: Dict) -> Dict:
        from siya.memory import get_memory
        memory = get_memory()

        fact_type = params.get("type")
        data = params.get("data", {})

        if fact_type == "profile":
            result = memory.profile.add_fact(
                data.get("category", "notes"),
                data.get("value", ""),
                data.get("kind", ""),
                data.get("source", "you")
            )
            return {"added": True, "message": result}
        elif fact_type == "rule":
            result = memory.rules.add_rule(data.get("content", ""))
            return {"added": True, "message": result}
        elif fact_type == "workflow":
            memory.workflows.remember(data.get("pattern", ""), data.get("commands", []))
            return {"added": True}
        elif fact_type == "skill":
            result = memory.skills.learn(
                data.get("key", ""),
                data.get("commands", []),
                data.get("reply", ""),
                data.get("task", "")
            )
            return {"added": result is not None}

        raise JSONRPCError.from_code(ErrorCode.INVALID_PARAMS, f"Unknown fact type: {fact_type}")

    return {
        "memory.search": search,
        "memory.add": add_fact,
    }


def create_provider_methods():
    """Create provider method handlers."""

    def list_models(params: Dict) -> Dict:
        import asyncio
        from siya.providers import get_registry
        registry = get_registry()

        include_local = params.get("include_local", True)
        capabilities = params.get("capabilities", [])

        async def _list():
            await registry.refresh_all()
            all_models = registry.list_models()

            filtered = []
            for model in all_models:
                if not include_local and model.provider.startswith("local-"):
                    continue
                if capabilities:
                    caps = model.capabilities
                    if not all(caps.get(c, False) for c in capabilities):
                        continue
                filtered.append({
                    "id": model.id,
                    "name": model.name,
                    "provider": model.provider,
                    "capabilities": model.capabilities,
                    "modalities": model.modalities,
                    "context_window": model.context_window,
                    "max_output_tokens": model.max_output_tokens,
                    "metadata": model.metadata
                })
            return filtered

        models = asyncio.run(_list())
        return {"models": models}

    def health_check(params: Dict) -> Dict:
        import asyncio
        from siya.providers import get_registry
        registry = get_registry()

        provider_name = params.get("provider")
        if not provider_name:
            # Check all
            async def _check_all():
                await registry.refresh_all()
                results = {}
                for name, adapter in registry._providers.items():
                    health = await adapter.health_check()
                    results[name] = {
                        "healthy": health.healthy,
                        "latency_ms": health.latency_ms,
                        "model_count": health.model_count,
                        "last_check": health.last_check,
                        "error": health.error
                    }
                return results

            return {"providers": asyncio.run(_check_all())}

        provider = registry.get(provider_name)
        if not provider:
            raise JSONRPCError.from_code(ErrorCode.PROVIDER_UNAVAILABLE, f"Provider not found: {provider_name}")

        health = asyncio.run(provider.health_check())
        return {
            "provider": provider_name,
            "healthy": health.healthy,
            "latency_ms": health.latency_ms,
            "model_count": health.model_count,
            "last_check": health.last_check,
            "error": health.error
        }

    def select_provider(params: Dict) -> Dict:
        from siya.providers import get_registry
        from siya.core.orchestrator import get_orchestrator

        model = params.get("model")
        routing = params.get("routing", "balanced")
        fallback_chain = params.get("fallback_chain", [])

        orchestrator = get_orchestrator()
        # This would update preferences
        # For now, just validate model exists
        registry = get_registry()
        provider = registry.get_for_model(model) if model else None

        return {
            "selected": provider is not None,
            "effective_model": model,
            "effective_provider": provider.provider_name if provider else None
        }

    return {
        "provider.list": list_models,
        "provider.health": health_check,
        "provider.select": select_provider,
    }


def register_all_methods(server, event_emitter: ProtocolEventEmitter):
    """Register all service methods with the server."""
    methods = {}
    methods.update(create_assistant_methods(event_emitter))
    methods.update(create_agent_methods(event_emitter))
    methods.update(create_memory_methods())
    methods.update(create_provider_methods())

    for name, handler in methods.items():
        server.registry.register(name, handler)

    # Mark methods as ready when their service is ready
    def mark_service_ready(service_name: str):
        for name, handler in methods.items():
            if name.startswith(service_name + "."):
                handler._service_ready = True

    # This would be called when services initialize
    # For now, mark all as ready
    for name, handler in methods.items():
        handler._service_ready = True