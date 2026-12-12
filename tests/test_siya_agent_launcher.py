"""Tests for SIYA Agent Launcher fixes."""

import os
import sys
import tempfile
import json
import pytest
from unittest.mock import patch, MagicMock, Mock

# Set up test environment
test_dir = tempfile.TemporaryDirectory(prefix='siya-test-')
os.environ['SIYA_DIR'] = test_dir.name
os.environ['SIYA_POSTHOG_KEY'] = ''
os.environ['ATTICUS_DIR'] = test_dir.name

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def test_agent_task_dataclass_fields():
    """Test AgentTask dataclass field access (not .get())."""
    from siya.agents.runtime import AgentTask, AgentStatus

    task = AgentTask(
        id='test-123',
        directory='/tmp/test',
        created=1234567890.0,
        title='Test Task',
        brief='Test brief',
        model='sonnet',
        status=AgentStatus.RUNNING
    )

    # Test direct field access (not .get())
    assert task.id == 'test-123'
    assert task.title == 'Test Task'
    assert task.brief == 'Test brief'
    assert task.model == 'sonnet'
    assert task.status == AgentStatus.RUNNING
    assert task._model == ''  # private field
    assert task._requested_model == ''


def test_agent_task_field_access_not_dict():
    """Test that AgentTask doesn't have .get() method (it's a dataclass)."""
    from siya.agents.runtime import AgentTask, AgentStatus

    task = AgentTask(
        id='test-123',
        directory='/tmp/test',
        created=1234567890.0
    )

    # Should not have .get() method like a dict
    assert not hasattr(task, 'get')


def test_claude_launcher_creation():
    """Test ClaudeLauncher can be created."""
    from siya.agents.runtime import ClaudeLauncher, AgentLauncherRegistry

    launcher = ClaudeLauncher()
    assert launcher.get_executable_name() == 'claude'
    assert hasattr(launcher, 'claude_path')


def test_launcher_registry():
    """Test AgentLauncherRegistry registration and lookup."""
    from siya.agents.runtime import AgentLauncherRegistry, ClaudeLauncher

    registry = AgentLauncherRegistry()
    launcher = ClaudeLauncher()

    registry.register('test-claude', launcher, default=True)

    assert registry.get('test-claude') is launcher
    assert registry.get_default() is launcher
    assert 'test-claude' in registry.list_available()


def test_launcher_registry_get_default_fallback():
    """Test get_default returns first available when no default set."""
    from siya.agents.runtime import AgentLauncherRegistry, ClaudeLauncher

    registry = AgentLauncherRegistry()
    launcher1 = ClaudeLauncher()
    launcher2 = ClaudeLauncher()

    registry.register('launcher1', launcher1)
    registry.register('launcher2', launcher2)

    # No default set, should return first available
    default = registry.get_default()
    assert default in (launcher1, launcher2)


def test_agent_runtime_initialization():
    """Test AgentRuntime initializes without NameError."""
    from siya.agents.runtime import AgentRuntime

    runtime = AgentRuntime()
    assert runtime is not None
    assert runtime.tasks == {}
    assert runtime.processes == {}
    assert runtime.lock is not None


def test_agent_runtime_with_custom_launcher():
    """Test AgentRuntime can use custom launcher name."""
    from siya.agents.runtime import AgentRuntime

    runtime = AgentRuntime(launcher_name='claude')
    assert runtime.launcher_name == 'claude'


def test_get_agent_runtime_singleton():
    """Test get_agent_runtime returns singleton."""
    from siya.agents.runtime import get_agent_runtime, AgentRuntime

    runtime1 = get_agent_runtime()
    runtime2 = get_agent_runtime()
    assert runtime1 is runtime2
    assert isinstance(runtime1, AgentRuntime)


def test_claude_launcher_is_available():
    """Test ClaudeLauncher.is_available checks for executable."""
    from siya.agents.runtime import ClaudeLauncher

    launcher = ClaudeLauncher()

    with patch('shutil.which', return_value='/usr/bin/claude'):
        assert launcher.is_available() is True

    with patch('shutil.which', return_value=None):
        assert launcher.is_available() is False


def test_claude_launcher_launch_missing_executable():
    """Test launch returns None when executable not found."""
    from siya.agents.runtime import ClaudeLauncher, AgentTask, AgentStatus

    with patch('shutil.which', return_value=None):
        launcher = ClaudeLauncher(claude_path=None)
        task = AgentTask(id='test', directory='/tmp', created=0)
        result = launcher.launch(task, 'sonnet', 'system', 'tools', {}, '/tmp')
        assert result is None


@patch('siya.agents.runtime.subprocess.Popen')
def test_claude_launcher_launch_success(mock_popen):
    """Test successful process launch."""
    from siya.agents.runtime import ClaudeLauncher, AgentTask, AgentStatus

    mock_process = MagicMock()
    mock_popen.return_value = mock_process

    with patch('shutil.which', return_value='/fake/claude'):
        launcher = ClaudeLauncher(claude_path='/fake/claude')

        task = AgentTask(
            id='test-123',
            directory='/tmp/test',
            created=0,
            model='sonnet'
        )

        with patch('tempfile.TemporaryFile') as mock_temp, \
             patch('atexit.register'):

            mock_temp.return_value = MagicMock()
            result = launcher.launch(task, 'sonnet', 'system prompt', 'Bash,Read', {}, '/tmp')

            assert result is mock_process
            mock_popen.assert_called_once()
            # Verify args
            args = mock_popen.call_args[0][0]
            assert args[0] == '/fake/claude'
            assert '-p' in args
            assert '--input-format' in args
            assert 'stream-json' in args
            assert '--model' in args
            assert 'sonnet' in args


def test_claude_launcher_launch_exception():
    """Test launch handles exceptions properly."""
    from siya.agents.runtime import ClaudeLauncher, AgentTask, AgentStatus

    with patch('shutil.which', return_value='/fake/claude'):
        launcher = ClaudeLauncher(claude_path='/fake/claude')

        with patch('subprocess.Popen', side_effect=OSError('Permission denied')), \
             patch('tempfile.TemporaryFile'):

            task = AgentTask(id='test', directory='/tmp', created=0)

            try:
                launcher.launch(task, 'sonnet', 'system', 'tools', {}, '/tmp')
                assert False, "Should have raised OSError"
            except OSError as e:
                assert 'Failed to launch claude' in str(e)


def test_agent_runtime_default_launch_uses_launcher():
    """Test AgentRuntime._default_launch uses launcher registry."""
    from siya.agents.runtime import AgentRuntime, AgentTask, AgentStatus

    runtime = AgentRuntime()

    # Mock the launcher
    mock_launcher = MagicMock()
    mock_process = MagicMock()
    mock_launcher.launch.return_value = mock_process
    mock_launcher.is_available.return_value = True

    with patch('siya.agents.runtime.get_launcher_registry') as mock_registry:
        mock_registry.return_value.get_default.return_value = mock_launcher

        task = AgentTask(
            id='test-123',
            directory='/tmp/test',
            created=0,
            _model='sonnet'
        )

        result = runtime._default_launch(task)

        assert result is mock_process
        mock_launcher.launch.assert_called_once()


def test_agent_task_serialization():
    """Test AgentTask can be serialized to dict."""
    from siya.agents.runtime import AgentTask, AgentStatus

    task = AgentTask(
        id='test-123',
        directory='/tmp/test',
        created=1234567890.0,
        title='Test Task',
        status=AgentStatus.RUNNING,
        model='sonnet',
        cost=0.001
    )

    data = task.__dict__.copy()
    data['status'] = data['status'].value

    assert data['id'] == 'test-123'
    assert data['status'] == 'running'
    assert data['model'] == 'sonnet'


def test_no_shell_injection_in_launcher():
    """Test launcher uses argument arrays, not shell strings."""
    from siya.agents.runtime import ClaudeLauncher, AgentTask
    import subprocess

    with patch('shutil.which', return_value='/fake/claude'):
        launcher = ClaudeLauncher(claude_path='/fake/claude')

        with patch('subprocess.Popen') as mock_popen, \
             patch('tempfile.TemporaryFile'), \
             patch('atexit.register'):

            mock_popen.return_value = MagicMock()

            task = AgentTask(id='test', directory='/tmp', created=0)

            launcher.launch(task, 'sonnet', 'system', 'tools', {}, '/tmp')

            # Verify Popen called with list, not string
            args, kwargs = mock_popen.call_args
            assert isinstance(args[0], list)
            # No shell=True
            assert kwargs.get('shell') is not True


def test_launcher_registry_custom_launcher():
    """Test registering custom launchers for future providers."""
    from siya.agents.runtime import AgentLauncherRegistry, AgentLauncher

    class MockLauncher(AgentLauncher):
        def __init__(self):
            self._available = True

        def get_executable_name(self):
            return 'mock-launcher'

        def launch(self, task, model, system_prompt, tools, env, cwd):
            return None

        def is_available(self):
            return self._available

    registry = AgentLauncherRegistry()
    mock_launcher = MockLauncher()

    registry.register('mock', mock_launcher, default=True)

    assert registry.get('mock') is mock_launcher
    assert registry.get_default() is mock_launcher
    assert 'mock' in registry.list_available()

    mock_launcher._available = False
    assert 'mock' not in registry.list_available()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])