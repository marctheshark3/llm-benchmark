"""Mock HTTP tool with deterministic canned responses."""

import json

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult


def _http_get(args: dict, ctx: ToolContext) -> ToolResult:
    url = args["url"]
    fixtures = ctx.state.get("http_fixtures", {})

    if url in fixtures:
        response = fixtures[url]
        if isinstance(response, dict):
            return ToolResult(content=json.dumps(response))
        return ToolResult(content=str(response))

    return ToolResult(
        content=f"No mock response configured for URL: {url}. "
                f"Available URLs: {list(fixtures.keys())}",
        is_error=True,
    )


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="http_get",
            description="Fetch the content of a URL via HTTP GET. Returns the response body.",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"},
                },
                "required": ["url"],
            },
        ),
        callable=_http_get,
    ))
