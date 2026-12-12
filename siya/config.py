"""SIYA Configuration - Paths, constants, and environment setup."""

import os
import sys
import platform
import plistlib
import re
import json
import tempfile
import fcntl
from pathlib import Path

# Base paths
HOME = os.path.expanduser('~')
DIR = os.environ.get('SIYA_DIR') or os.path.join(HOME, '.config/siya')
ATTICUS_DIR = os.environ.get('ATTICUS_DIR') or os.path.join(HOME, '.config/atticus')  # Legacy compatibility

# File paths
ME_FILE = os.path.join(DIR, 'me.json')
MEMORY_FILE = os.path.join(DIR, 'memory.md')
RECENT_FILE = os.path.join(DIR, 'recent.jsonl')
PREFS_FILE = os.path.join(DIR, 'settings.json')
WORKFLOWS_FILE = os.path.join(DIR, 'workflows.json')
SKILLS_FILE = os.path.join(DIR, 'skills.json')
CHATS_FILE = os.path.join(DIR, 'chats.json')
LICENSE_FILE = os.path.join(DIR, 'license')
LOG_FILE = os.path.join(DIR, 'log.jsonl')
DRAW_GEOMETRY_FILE = os.path.join(DIR, 'draw-geometry.jsonl')
AGENT_CONNECTORS_FILE = os.path.join(DIR, 'agent-connectors.json')
WEB_CAPABILITIES_FILE = os.path.join(DIR, 'web-capabilities.json')
IMPROVE_ASKED_FILE = os.path.join(DIR, 'improve-asked')
ASK_ENV_FILE = 'ask-env.json'

# Agent directories
AGENTS_DIR = os.path.join(DIR, 'agents')
AGENT_GATES_DIR = os.path.join(DIR, 'agent-gates')
PENDING_HANDOFFS_DIR = os.path.join(DIR, 'pending-handoffs')
WATCHING_DIR = os.path.join(DIR, 'watching')
ANSWERS_DIR = os.path.join(DIR, 'answers')

# Whisper models directory
WHISPER_DIR = os.path.join(DIR, 'whisper')

# Caches
PYCACHE_PREFIX = os.path.expanduser('~/Library/Caches/Siya')
CLAUDE_PLUGIN_CACHE_DIR = os.path.join(DIR, 'claude-plugins')

# Executable paths
ME = os.path.abspath(__file__) if '__file__' in globals() else sys.argv[0]
APP = os.environ.get('SIYA_APP') or os.path.join(HOME, 'Applications/Siya.app/Contents/MacOS/Siya')
ATTICUS_APP = os.environ.get('ATTICUS_APP') or os.path.join(HOME, 'Applications/Atticus.app/Contents/MacOS/Atticus')

# Version info
APP_VERSION = 'unknown'
APP_COMMIT = 'unknown'
try:
    APP_VERSION = Path(ME).with_name('VERSION').read_text().strip()
except OSError:
    try:
        with open(Path(ME).parents[1] / 'Info.plist', 'rb') as f:
            info = plistlib.load(f)
        APP_VERSION = info.get('CFBundleShortVersionString', 'unknown')
        APP_COMMIT = info.get('SiyaCommit', 'unknown')
    except (OSError, ValueError):
        pass

# PATH for subprocesses
SYSTEM_BIN = '/usr/bin:/bin:/usr/sbin:/sbin'
os.environ['PATH'] = f"/opt/homebrew/bin:/usr/local/bin:{HOME}/.local/bin:{HOME}/.claude/local:/usr/bin:/bin:/usr/sbin:" + os.environ.get('PATH', '')

# Constants
GUMROAD_PRODUCT = ''
BUY_URL = 'https://3370759087892.gumroad.com/l/atticus'
POSTHOG_KEY = os.environ.get('SIYA_POSTHOG_KEY', os.environ.get('ATTICUS_POSTHOG_KEY', 'phc_mGpLLzJtYTToBF8uSkqkUxMMG9ANmQWKDBnpsRDmzy6P'))

# Screenshot temp path
SHOT = '/tmp/siya-screen'

# Categories for user profile
CATEGORIES = {
    'basics': 'Basics',
    'contact': 'Contact',
    'places': 'Places',
    'school_work': 'School & work',
    'links': 'Links & handles',
    'preferences': 'Preferences',
    'people': 'People',
    'notes': 'Notes',
}

SOURCES = ('you', 'contacts', 'mail', 'learned', 'ai')
SENSITIVE_PATTERN = re.compile(r'\b(ssn|social security|credit card|debit card|card number|cvv|password|passcode|pin|health|medical|money|income|salary|bank|routing)\b', re.I)

# Budget limits
BUDGET = {'usd': 0.002, 'secs': 6}

# Denied commands (hard blocks)
DENIED_COMMANDS = ('rm', 'rmdir', 'sudo', 'dd', 'diskutil', 'shutdown', 'reboot', 'halt', 'git push', 'srm')

# Safe commands that don't need approval
SAFE_OUT = ('ls', 'cat', 'head', 'tail', 'grep', 'find', 'stat', 'file', 'which', 'pwd', 'echo', 'printf', 'date', 'wc', 'sort', 'uniq', 'cut', 'awk', 'sed', 'tr', 'basename', 'dirname', 'readlink', 'realpath', 'test', '[')

# Agent read-only commands for permissions
AGENT_READS = ('ls', 'cat', 'head', 'tail', 'grep', 'find', 'stat', 'file', 'which', 'pwd', 'echo', 'printf', 'date', 'wc', 'sort', 'uniq', 'cut', 'awk', 'sed', 'tr', 'basename', 'dirname', 'readlink', 'realpath', 'test', '[')

# Runnable file extensions
RUNNABLE_EXTS = ('.command', '.tool', '.terminal', '.sh', '.zsh', '.bash', '.app', '.workflow', '.action', '.jar', '.fileloc')
APP_DIRS = ('/Applications/', '/System/Applications/', os.path.join(HOME, 'Applications') + '/')

# Local server defaults
LOCAL_SERVERS = (
    ('Ollama', 'http://localhost:11434', 'http://127.0.0.1:11434'),
    ('LM Studio', 'http://localhost:1234', 'http://127.0.0.1:1234'),
    ('llama.cpp', 'http://localhost:8080', 'http://127.0.0.1:8080'),
    ('vLLM', 'http://localhost:8000', 'http://127.0.0.1:8000'),
)

# Codex reasoning tiers
CODEX_TIERS = {'codex-quick': 'low', 'codex-work': 'medium', 'codex-show': 'medium', 'codex-capable': 'high'}
CODEX_EFFORTS = ('minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra')

# Codex home directory
def codex_home():
    return os.environ.get('CODEX_HOME') or os.path.join(HOME, '.codex')

CODEX_HOME = codex_home()

# Meeting constants
MEETING_BRIEF_LIMIT = 2000
MEETING_DEMO_BRIEF = "Demo meeting: Atticus listens and answers questions during calls."

# Trigger patterns for special markers
TRIGGER_PATTERN = re.compile(r'\[(?:agent-result|agent-plan|agent-tools|replay|tip|unlearn|sonnet|explain|DRAW:|STEPS?|PLAN|DONE|point)[^\]]*\]', re.I)

# Internal task markers
INTERNAL_TASK_MARKERS = ('\x00TASK_START\x00', '\x00TASK_END\x00')

# Stop words for search
STOP_WORDS = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his', 'her', 'its', 'our', 'their', 'mine', 'yours', 'his', 'hers', 'ours', 'theirs'}

# Global state (minimal, for compatibility)
TURN = {}
INNER = bool(os.environ.get('SIYA_ASK') or os.environ.get('ATTICUS_ASK'))


def ensure_dirs():
    """Create all required directories with proper permissions."""
    for path in (DIR, AGENTS_DIR, AGENT_GATES_DIR, PENDING_HANDOFFS_DIR, WATCHING_DIR, ANSWERS_DIR, WHISPER_DIR, CLAUDE_PLUGIN_CACHE_DIR):
        os.makedirs(path, mode=0o700, exist_ok=True)


def agent_gate_dir(agent_directory):
    """Get the gate directory for an agent."""
    return os.path.join(AGENT_GATES_DIR, os.path.basename(os.path.normpath(agent_directory)))


def request_file(directory):
    """Get the request file path for an ask/agent directory."""
    return os.path.join(directory, 'request')


def question_path(directory):
    """Get the question file path for an ask directory."""
    return os.path.join(ANSWERS_DIR, os.path.basename(os.path.normpath(directory)) + '.q')


def question_answer_path(directory, question):
    """Get the answer file path for a question."""
    return question.get('_a', '')


def private_json(path, data):
    """Write JSON atomically with restricted permissions."""
    folder = os.path.dirname(path)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=folder, delete=False) as f:
        try:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fchmod(f.fileno(), 0o600)
            os.replace(f.name, path)
        finally:
            if os.path.exists(f.name):
                os.unlink(f.name)


