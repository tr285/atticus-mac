"""Tests for SIYA core modules."""

import os
import sys
import tempfile
import json
import pytest

# Use scratch config for tests
test_dir = tempfile.TemporaryDirectory(prefix='siya-test-')
os.environ['SIYA_DIR'] = test_dir.name
os.environ['SIYA_POSTHOG_KEY'] = ''

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def test_config_imports():
    """Test that config module loads correctly."""
    from siya.config import DIR, HOME, CATEGORIES, ensure_dirs
    # SIYA_DIR is used directly as the config directory (like ATTICUS_DIR)
    assert DIR == test_dir.name
    assert 'basics' in CATEGORIES
    assert 'contact' in CATEGORIES
    ensure_dirs()
    assert os.path.isdir(DIR)


def test_provider_registry():
    """Test provider registry functionality."""
    from siya.providers import ProviderRegistry, AnthropicCompatibleAdapter, NVIDIANIMAdapter, get_registry

    registry = ProviderRegistry()

    # Test registration
    adapter = AnthropicCompatibleAdapter({'base_url': 'https://api.test.com', 'api_key': 'test'})
    registry.register('test', adapter)

    assert 'test' in registry.list_providers()
    assert registry.get('test') is adapter
    assert registry.get_for_model('any') is None  # No models cached yet


def test_nim_adapter_creation():
    """Test NVIDIA NIM adapter creation."""
    from siya.providers import NVIDIANIMAdapter, create_provider_from_config

    config = {
        'type': 'nvidia-nim',
        'nim_api_key': 'test-key',
        'base_url': 'https://integrate.api.nvidia.com/v1',
    }
    adapter = create_provider_from_config(config)
    assert adapter is not None
    assert isinstance(adapter, NVIDIANIMAdapter)
    assert adapter.provider_name == 'nvidia-nim'


def test_memory_system():
    """Test memory system initialization."""
    from siya.memory import get_memory, MemorySystem

    memory = get_memory()
    assert isinstance(memory, MemorySystem)
    assert memory.profile is not None
    assert memory.rules is not None
    assert memory.workflows is not None
    assert memory.skills is not None
    assert memory.chats is not None

    # Test empty profile
    profile = memory.profile.get_profile()
    assert profile['version'] == 2
    assert profile['facts'] == []


def test_profile_add_fact():
    """Test adding a fact to profile."""
    from siya.memory import get_memory

    memory = get_memory()

    # Add a fact
    result = memory.profile.add_fact('basics', 'Test User', 'name', 'you')
    assert result == 'saved'

    profile = memory.profile.get_profile()
    assert len(profile['facts']) == 1
    assert profile['facts'][0]['kind'] == 'name'
    assert profile['facts'][0]['value'] == 'Test User'


def test_rules_memory():
    """Test rules memory."""
    from siya.memory import get_memory

    memory = get_memory()

    # Add a rule
    result = memory.rules.add_rule('Always use metric units')
    assert result == 'saved'

    rules = memory.rules.get_rules()
    assert 'Always use metric units' in rules

    # Test temporary rule rejection
    result = memory.rules.add_rule('I remember that you like cats')
    assert 'not saved' in result


def test_workflows_memory():
    """Test workflows memory."""
    from siya.memory import get_memory

    memory = get_memory()

    # Remember a workflow
    memory.workflows.remember('open notes', ['open -a Notes'])
    workflow = memory.workflows.get('open notes')
    assert 'open -a Notes' in workflow


def test_skills_memory():
    """Test skills/shortcuts memory."""
    from siya.memory import get_memory

    memory = get_memory()

    # Learn a skill
    result = memory.skills.learn('test skill', ['echo hello'], 'Done')
    assert result is True

    skill = memory.skills.get('test skill')
    assert skill['cmds'] == ['echo hello']

    # Unlearn
    result = memory.skills.unlearn('test skill')
    assert result is True


def test_semantic_memory():
    """Test semantic memory (SQLite + FTS5)."""
    from siya.memory.semantic import SemanticMemory

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, 'test_semantic.db')
        semantic = SemanticMemory(db_path)

        # Add entries
        id1 = semantic.add('User prefers dark mode', 'profile', {'category': 'preferences'})
        id2 = semantic.add('Rule: always use metric units', 'rule', {'rule': 'always use metric units'})
        id3 = semantic.add('Workflow: open notes -> open -a Notes', 'workflow', {'pattern': 'open notes'})

        # Search FTS
        results = semantic.search_fts('dark mode', limit=5)
        assert len(results) == 1
        assert 'dark mode' in results[0].content.lower()

        results = semantic.search_fts('metric', limit=5)
        assert len(results) == 1
        assert 'metric' in results[0].content.lower()

        # Test stats
        stats = semantic.get_stats()
        assert stats['total'] == 3
        assert stats['by_source']['profile'] == 1
        assert stats['by_source']['rule'] == 1
        assert stats['by_source']['workflow'] == 1


def test_orchestrator():
    """Test orchestrator initialization."""
    from siya.core.orchestrator import get_orchestrator, RequestOrchestrator

    orchestrator = get_orchestrator()
    assert isinstance(orchestrator, RequestOrchestrator)
    assert orchestrator.registry is not None
    assert orchestrator.router is not None


def test_agent_runtime():
    """Test agent runtime initialization."""
    from siya.agents.runtime import get_agent_runtime, AgentRuntime

    runtime = get_agent_runtime()
    assert isinstance(runtime, AgentRuntime)
    assert runtime.tasks == {}
    assert runtime.processes == {}


if __name__ == '__main__':
    pytest.main([__file__, '-v'])