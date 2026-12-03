"""social_media_agent — drafting and triage stay in the YAML prompt; Python
owns the counts.

WHY THIS MODULE EXISTS:

  A post's length decides whether it fits the platform. A model's own
  character count is often wrong, so this module measures it:

  - char_count  = len(variant_text) for every scheduled post.
  - A post longer than its char_limit is NOT scheduled: its platform moves
    to rejected_for_length and requires_copy_rewrite becomes true, so the
    copy goes back for a rewrite instead of being published over-length.
  - scheduled_count / triaged_count / escalations_count = the list lengths.
"""
from __future__ import annotations

import json
import re
from typing import Any

from leafmesh import LeafMeshLogger

logger = LeafMeshLogger(__name__)


def _parse_json(text: Any) -> dict[str, Any]:
    if isinstance(text, dict):
        return dict(text)
    if not isinstance(text, str):
        return {}
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            parsed = json.loads(m.group(0))
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


def _limit(value: Any) -> int | None:
    try:
        n = int(value)
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def measure(out: dict[str, Any]) -> dict[str, Any]:
    """Set the counts from the data itself; pull over-length posts."""
    scheduled: list[dict[str, Any]] = []
    rejected = [str(p) for p in (out.get("rejected_for_length") or []) if p]
    for post in out.get("scheduled") or []:
        if not isinstance(post, dict):
            continue
        post = dict(post)
        post["char_count"] = len(str(post.get("variant_text") or ""))
        limit = _limit(post.get("char_limit"))
        if limit is not None and post["char_count"] > limit:
            platform = str(post.get("platform") or "")
            if platform and platform not in rejected:
                rejected.append(platform)
            logger.info(f"[social] {post.get('post_id', '?')} is {post['char_count']} chars "
                        f"> limit {limit}; sent back for a rewrite")
            continue
        scheduled.append(post)
    if "scheduled" in out or scheduled:
        out["scheduled"] = scheduled
        out["scheduled_count"] = len(scheduled)
    if rejected or "rejected_for_length" in out:
        out["rejected_for_length"] = rejected
    if rejected:
        out["requires_copy_rewrite"] = True
    for items, count in (("triaged", "triaged_count"), ("escalations", "escalations_count")):
        if isinstance(out.get(items), list):
            out[count] = len(out[items])
    return out


async def social_media_agent(llm_response: Any, input_data: Any, context: Any) -> dict[str, Any]:
    return measure(_parse_json(llm_response))
