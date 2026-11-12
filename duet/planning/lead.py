"""Embedded planning instructions and their content identity."""
from importlib.resources import files
import hashlib


def prompt_identity():
    return hashlib.sha256(files('duet.planning').joinpath('prompts/planning.md').read_bytes()).hexdigest()


def load_prompt():
    return files('duet.planning').joinpath('prompts/planning.md').read_text(encoding='utf-8')
