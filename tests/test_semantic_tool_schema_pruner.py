import unittest
from semantic_tool_schema_pruner import ToolSchemaPruner


class TestSemanticToolSchemaPruner(unittest.TestCase):
    def test_prunes_irrelevant_and_keeps_pinned_and_deps(self):
        tools = [
            {"name": "core_help", "description": "Get help"},
            {"name": "k8s_auth", "description": "Authenticate Kubernetes cluster"},
            {"name": "k8s_deploy", "description": "Deploy container to Kubernetes pod"},
            {"name": "billing_tax", "description": "Calculate VAT tax"},
        ]
        pruner = ToolSchemaPruner(pinned_tools=["core_help"], dependencies={"k8s_deploy": ["k8s_auth"]})
        res = pruner.prune(tools, query="deploy kubernetes pod", max_tools=3)
        names = [t["name"] for t in res.selected_tools]
        self.assertIn("core_help", names)
        self.assertIn("k8s_deploy", names)
        self.assertIn("k8s_auth", names)
        self.assertNotIn("billing_tax", names)
        self.assertGreater(res.saved_tokens, 0)


if __name__ == "__main__":
    unittest.main()
