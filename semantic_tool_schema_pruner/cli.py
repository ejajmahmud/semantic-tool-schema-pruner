"""CLI for Semantic Tool Schema Pruner."""
import argparse
import json
from .core import ToolSchemaPruner


def main():
    parser = argparse.ArgumentParser(description="Prune MCP tool schemas for a query")
    parser.add_argument("--query", default="search github issues")
    args = parser.parse_args()

    tools = [
        {"name": "github_search", "description": "Search GitHub issues and PRs"},
        {"name": "stripe_charge", "description": "Charge customer credit card"},
        {"name": "slack_post", "description": "Send message to Slack channel"},
    ]
    res = ToolSchemaPruner().prune(tools, args.query, max_tools=1)
    print(json.dumps({"selected": [t["name"] for t in res.selected_tools], "saved_tokens": res.saved_tokens}, indent=2))


if __name__ == "__main__":
    main()
