import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BACKEND_PATH = ROOT / "Backend"
ORCHESTRATOR_PATH = ROOT / "Backend" / "orchestrator"
BILLING_PATH = ROOT / "Backend" / "billing"
ANALYTICS_PATH = ROOT / "Backend" / "analytics"
SESSION_MANAGER_PATH = ROOT / "Backend" / "session-manager"
TEMPLATES_PATH = ROOT / "Backend" / "templates"
VOICE_EFFECTS_PATH = ROOT / "Backend" / "voice-effects"
PYTHON_SDK_PATH = ROOT / "clients" / "sdk" / "python"

for module_path in (
    BACKEND_PATH,
    ORCHESTRATOR_PATH,
    BILLING_PATH,
    ANALYTICS_PATH,
    SESSION_MANAGER_PATH,
    TEMPLATES_PATH,
    VOICE_EFFECTS_PATH,
    PYTHON_SDK_PATH,
):
    normalized = str(module_path)
    if normalized not in sys.path:
        sys.path.insert(0, normalized)

# Force deterministic defaults for local test runs regardless of developer .env values.
os.environ["VOICEFORGE_API_KEYS"] = ""
os.environ["VOICEFORGE_API_KEY_SCOPES"] = ""
os.environ["VOICEFORGE_API_KEY_RECORDS"] = ""
os.environ["VOICEFORGE_API_KEY_REVOKED"] = ""
os.environ["VOICEFORGE_API_KEY_EXPIRES"] = ""
os.environ["VOICEFORGE_USER_AUTH_ENABLED"] = "false"
os.environ["VOICEFORGE_USER_AUTH_USERS"] = ""
os.environ["VOICEFORGE_CONVERSATION_INFERENCE_MODE"] = "mock"
os.environ["VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL"] = ""
os.environ["VOICEFORGE_CONVERSATION_INFERENCE_API_KEY"] = ""
os.environ["VOICEFORGE_BILLING_ENABLED"] = "false"
os.environ["VOICEFORGE_ANALYTICS_ENABLED"] = "false"
os.environ["VOICEFORGE_RATE_LIMIT_ENABLED"] = "false"
os.environ["VOICEFORGE_VOICE_ENROLLMENT_ENABLED"] = "false"
os.environ["VOICEFORGE_VOICE_PROFILES_ENABLED"] = "false"
