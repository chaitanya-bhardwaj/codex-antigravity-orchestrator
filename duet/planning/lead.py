"""Planning lead boundary. Live execution stays disabled until restrictions are verified."""
from importlib.resources import files
from .models import PlanningError
import hashlib


def prompt_identity():
    return hashlib.sha256(files('duet.planning').joinpath('prompts/planning.md').read_bytes()).hexdigest()


def load_prompt():
    return files('duet.planning').joinpath('prompts/planning.md').read_text(encoding='utf-8')


async def unavailable_lead(request):
    raise PlanningError('capability_unavailable', 'Real Codex planning restrictions are not verified')
