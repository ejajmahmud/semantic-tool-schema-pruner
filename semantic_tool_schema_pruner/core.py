"""BM25 + dependency-aware tool schema pruner for large MCP tool catalogs."""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set


_WORD_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> List[str]:
    return _WORD_RE.findall(text.replace("_", " ").replace("-", " ").lower())


def _tool_tokens(tool: Dict[str, Any]) -> List[str]:
    parts = [str(tool.get("name", "")), str(tool.get("description", ""))]
    params = tool.get("inputSchema") or tool.get("parameters") or {}
    if isinstance(params, dict):
        props = params.get("properties") or {}
        if isinstance(props, dict):
            parts.extend(props.keys())
    return _tokenize(" ".join(parts))


def _estimate_schema_tokens(tool: Dict[str, Any]) -> int:
    return max(1, (len(json.dumps(tool)) + 3) // 4)


@dataclass
class PruneResult:
    selected_tools: List[Dict[str, Any]]
    original_tokens: int
    kept_tokens: int
    saved_tokens: int
    scores: Dict[str, float] = field(default_factory=dict)


class ToolSchemaPruner:
    """Scores and selects the minimal relevant subset of MCP/OpenAI tool schemas."""

    def __init__(
        self,
        pinned_tools: Optional[Iterable[str]] = None,
        dependencies: Optional[Dict[str, List[str]]] = None,
    ):
        self.pinned: Set[str] = set(pinned_tools or [])
        self.dependencies: Dict[str, List[str]] = dependencies or {}

    def prune(
        self,
        tools: List[Dict[str, Any]],
        query: str,
        max_tools: int = 8,
        max_tokens: Optional[int] = None,
    ) -> PruneResult:
        if not tools:
            return PruneResult([], 0, 0, 0, {})
        q_tokens = _tokenize(query)
        docs = [_tool_tokens(t) for t in tools]
        n_docs = len(docs)
        avg_dl = sum(len(d) for d in docs) / max(1, n_docs)

        df: Counter = Counter()
        for d in docs:
            for w in set(d):
                df[w] += 1

        k1, b = 1.5, 0.75
        raw_scores: Dict[str, float] = {}
        by_name: Dict[str, Dict[str, Any]] = {}
        for tool, doc in zip(tools, docs):
            name = str(tool.get("name", ""))
            by_name[name] = tool
            tf = Counter(doc)
            dl = len(doc) or 1
            score = 0.0
            for q in q_tokens:
                if q not in tf:
                    continue
                idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
                num = tf[q] * (k1 + 1.0)
                den = tf[q] + k1 * (1.0 - b + b * (dl / avg_dl))
                score += idf * (num / den)
            raw_scores[name] = round(score, 4)

        selected_names: List[str] = []
        seen: Set[str] = set()

        def add_with_deps(tname: str) -> None:
            if tname in seen or tname not in by_name:
                return
            seen.add(tname)
            selected_names.append(tname)
            for dep in self.dependencies.get(tname, []):
                if dep not in seen and dep in by_name:
                    seen.add(dep)
                    selected_names.append(dep)

        for p in sorted(self.pinned):
            add_with_deps(p)

        ranked = sorted(tools, key=lambda t: raw_scores.get(str(t.get("name", "")), 0.0), reverse=True)
        for t in ranked:
            if len(selected_names) >= max_tools:
                break
            add_with_deps(str(t.get("name", "")))

        selected_tools = [by_name[n] for n in selected_names[:max_tools]]
        if max_tokens is not None:
            budgeted: List[Dict[str, Any]] = []
            running = 0
            for t in selected_tools:
                tk = _estimate_schema_tokens(t)
                if running + tk <= max_tokens or str(t.get("name")) in self.pinned:
                    budgeted.append(t)
                    running += tk
            selected_tools = budgeted

        orig_toks = sum(_estimate_schema_tokens(t) for t in tools)
        kept_toks = sum(_estimate_schema_tokens(t) for t in selected_tools)
        return PruneResult(
            selected_tools=selected_tools,
            original_tokens=orig_toks,
            kept_tokens=kept_toks,
            saved_tokens=max(0, orig_toks - kept_toks),
            scores=raw_scores,
        )
