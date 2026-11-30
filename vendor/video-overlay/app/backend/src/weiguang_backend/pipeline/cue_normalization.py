"""Legacy compatibility only. Never rewrite AI-authored scene code.

The generation and repair pipelines validate the submitted source directly.
This file replaces the previously installed automatic rewriting module.
"""


def normalize_cue_blocks(blocks, log=None):
    """Compatibility for older imports; intentionally preserve all source."""
    return list(blocks)
