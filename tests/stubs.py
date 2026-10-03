"""Test doubles shared across test packages."""


class StubLLMProvider:
    """Returns a fixed structured output — tests LLM-path logic without a network."""

    def __init__(self, output=None, error: Exception | None = None) -> None:
        self.output, self.error, self.calls = output, error, 0

    def get_chat_model(self):
        return self

    def with_structured_output(self, _schema):
        return self

    async def ainvoke(self, _messages):
        self.calls += 1
        if self.error:
            raise self.error
        return self.output
