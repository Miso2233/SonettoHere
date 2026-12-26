"""并行工具返回的图片不能打断同一批工具结果。"""

import pytest
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableLambda

from agent.graph import CallAgentNode


@pytest.mark.asyncio
@pytest.mark.parametrize("replay", [False, True])
async def test_parallel_images_reach_model_after_all_results(replay: bool) -> None:
    system = SystemMessage(content="test")
    call = AIMessage(
        content="",
        tool_calls=[
            {"name": "read_image", "id": "a", "args": {}},
            {"name": "screenshot", "id": "b", "args": {}},
        ],
    )
    first = ToolMessage(content="read", tool_call_id="a")
    second = ToolMessage(content="captured", tool_call_id="b")
    image_a = HumanMessage(content=[{"type": "image_url", "image_url": {"url": "a"}}])
    image_b = HumanMessage(content=[{"type": "image_url", "image_url": {"url": "b"}}])
    tail: list[BaseMessage] = [HumanMessage(content="继续")] if replay else []
    history: list[BaseMessage] = [call, first, image_a, second, image_b, *tail]
    original = history.copy()

    async def model(messages: list[BaseMessage]) -> AIMessage:
        assert messages == [system, call, first, second, image_a, image_b, *tail]
        return AIMessage(content="ok")

    node = CallAgentNode(system, RunnableLambda(model))
    await node({"messages": history}, {})
    assert history == original


@pytest.mark.asyncio
async def test_incomplete_batch_does_not_borrow_later_results() -> None:
    system = SystemMessage(content="test")
    call = AIMessage(
        content="",
        tool_calls=[
            {"name": "read_image", "id": "a", "args": {}},
            {"name": "read_image", "id": "b", "args": {}},
        ],
    )
    history: list[BaseMessage] = [
        call,
        ToolMessage(content="read", tool_call_id="a"),
        HumanMessage(content=[{"type": "image_url", "image_url": {"url": "a"}}]),
        AIMessage(
            content="", tool_calls=[{"name": "read_image", "id": "b", "args": {}}]
        ),
        ToolMessage(content="missing", tool_call_id="b", status="error"),
    ]
    expected = [system, *history]

    async def model(messages: list[BaseMessage]) -> AIMessage:
        assert messages == expected
        return AIMessage(content="ok")

    await CallAgentNode(system, RunnableLambda(model))({"messages": history}, {})
