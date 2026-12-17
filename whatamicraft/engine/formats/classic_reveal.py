"""Reveal choreography and sound cues for the retired classic format."""
import json
from pathlib import Path

BLOCK_REVEALS = json.loads(Path(__file__).with_name('classic_reveals.json').read_text(encoding='utf-8'))


def block_reveal(block_id):
    return BLOCK_REVEALS.get(block_id, BLOCK_REVEALS['default'])
