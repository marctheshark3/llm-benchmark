"""Safe calculator tool using AST evaluation."""

import ast
import math
import operator

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult

_ALLOWED_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_ALLOWED_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "pi": math.pi,
    "e": math.e,
    "ceil": math.ceil,
    "floor": math.floor,
}


def _safe_eval(node):
    """Recursively evaluate an AST node with only safe operations."""
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, complex)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    elif isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_OPS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        return _ALLOWED_OPS[op_type](left, right)
    elif isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_OPS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
        operand = _safe_eval(node.operand)
        return _ALLOWED_OPS[op_type](operand)
    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS:
            func = _ALLOWED_FUNCS[node.func.id]
            args = [_safe_eval(a) for a in node.args]
            return func(*args)
        raise ValueError(f"Function not allowed: {ast.dump(node.func)}")
    elif isinstance(node, ast.Name):
        if node.id in _ALLOWED_FUNCS:
            val = _ALLOWED_FUNCS[node.id]
            if isinstance(val, (int, float)):
                return val
        raise ValueError(f"Unknown name: {node.id}")
    else:
        raise ValueError(f"Unsupported expression: {type(node).__name__}")


def _calculator(args: dict, ctx: ToolContext) -> ToolResult:
    expression = args["expression"].strip()
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree)
        return ToolResult(content=str(result))
    except Exception as e:
        return ToolResult(content=f"Calculation error: {e}", is_error=True)


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="calculator",
            description="Evaluate a mathematical expression safely. Supports +, -, *, /, **, sqrt, log, trig functions, etc.",
            input_schema={
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "Math expression to evaluate, e.g. 'sqrt(144) + 3**2'"},
                },
                "required": ["expression"],
            },
        ),
        callable=_calculator,
    ))
