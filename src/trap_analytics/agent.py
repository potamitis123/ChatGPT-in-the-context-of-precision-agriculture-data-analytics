"""Put a question to a LangChain agent that writes and runs its own pandas code.

Needs the `agent` extra and an OpenAI key in the environment variable OPENAI_API_KEY. OpenAI
bills API use separately from a ChatGPT subscription.
"""

import pandas as pd

CONTEXT = (
    "You are working with a pandas dataframe named 'df'. "
    "The column 'Counts' relates to insect captures. "
    "Column 'Temperature' relates to mean hourly temperature. "
    "Column 'Humidity' relates to mean hourly humidity. "
    "Column 'Lat' relates to the GPS coordinate latitude of the device. "
    "Column 'Long' relates to the GPS coordinate Longitude of the device. "
    "Column 'Name' relates to the name of the device. "
)


def ask(data: pd.DataFrame, question: str, model: str = "gpt-4", llm=None) -> str:
    """Answer a question about the data.

    The agent runs Python that the model wrote, on this computer and without a sandbox.
    """
    from langchain_experimental.agents import create_pandas_dataframe_agent

    if llm is None:
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(model=model, temperature=0)
    agent = create_pandas_dataframe_agent(llm, data, verbose=True, allow_dangerous_code=True)
    return agent.invoke({"input": CONTEXT + question})["output"]
