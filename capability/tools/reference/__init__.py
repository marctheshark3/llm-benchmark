"""Reference tool implementations for capability benchmarks."""

from capability.tools.registry import ToolSet, register_toolset

# Create and register the reference toolset
reference_toolset = ToolSet("reference")

# Import all tool modules — they register themselves with reference_toolset
from capability.tools.reference.filesystem import register as _reg_fs
from capability.tools.reference.python_exec import register as _reg_py
from capability.tools.reference.shell import register as _reg_shell
from capability.tools.reference.kv import register as _reg_kv
from capability.tools.reference.calculator import register as _reg_calc
from capability.tools.reference.http_mock import register as _reg_http

_reg_fs(reference_toolset)
_reg_py(reference_toolset)
_reg_shell(reference_toolset)
_reg_kv(reference_toolset)
_reg_calc(reference_toolset)
_reg_http(reference_toolset)

register_toolset(reference_toolset)
