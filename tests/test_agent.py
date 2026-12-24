import pandas as pd
import pytest

pytest.importorskip("langchain_experimental")
from langchain_core.language_models import FakeListChatModel

from trap_analytics.agent import ask


def test_agent_runs_the_code_it_is_given():
    model = FakeListChatModel(
        responses=[
            "Thought: count\nAction: python_repl_ast\nAction Input: df['Counts'].sum()",
            "Final Answer: 7 insects",
        ]
    )
    assert ask(pd.DataFrame({"Counts": [3, 4]}), "How many?", llm=model) == "7 insects"
