"""User's custom toolset.

To add your own tools:

1. Create a ToolSet("mine") and register your tool implementations.
2. Each tool needs a ToolSpec (name, description, input_schema) and a callable.
3. Tool names must match those used in task YAML files.

Example:

    from capability.tools.registry import ToolSet, ToolImpl, ToolContext, ToolResult, register_toolset
    from capability.providers.base import ToolSpec

    mine = ToolSet("mine")

    def my_read_file(args: dict, ctx: ToolContext) -> ToolResult:
        # Your custom implementation
        path = ctx.workspace / args["path"]
        return ToolResult(content=path.read_text())

    mine.register(ToolImpl(
        spec=ToolSpec(name="read_file", description="Read a file", input_schema={...}),
        callable=my_read_file,
    ))

    register_toolset(mine)

Then run with: python -m capability.run --tools-impl mine
"""
