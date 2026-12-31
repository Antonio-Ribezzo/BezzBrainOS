"""Compatibility facade for the unified PersonalAIOS orchestrator."""
from bezzbrainos.runtime.orchestrator import Decision, PRIVATE, URGENT, decide_route


def classify(prompt: str, mode: str = 'auto', *, private: bool = False,
             urgent: bool = False) -> Decision:
    return decide_route(prompt, mode, private=private, urgent=urgent)
