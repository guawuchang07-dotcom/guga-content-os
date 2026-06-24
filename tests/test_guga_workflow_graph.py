import importlib.util
import unittest


@unittest.skipIf(importlib.util.find_spec("langgraph") is None, "langgraph is not installed in this environment")
class GugaWorkflowGraphTests(unittest.TestCase):
    def test_guga_workflow_graph_builds_without_compiling_checkpointer(self):
        from app.graph.guga_workflow import build_guga_workflow_graph, initial_guga_state

        graph = build_guga_workflow_graph()
        state = initial_guga_state(topic_direction="AI 内容工作流", user_id="user-1", thread_id="thread-1")

        self.assertIsNotNone(graph)
        self.assertEqual(state["account_id"], "guga-ai-lab")
        self.assertEqual(state["topic_direction"], "AI 内容工作流")


if __name__ == "__main__":
    unittest.main()

