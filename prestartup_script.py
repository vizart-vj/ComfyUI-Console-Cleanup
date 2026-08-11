# Executed by ComfyUI before normal custom-node imports.
# Load the adjacent filter module under a unique name so no core files are modified.
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE_NAME = "_comfy_console_cleanup_filter"
module = sys.modules.get(MODULE_NAME)
if module is None:
    spec = importlib.util.spec_from_file_location(MODULE_NAME, HERE / "console_filter.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)

state = module.install_filter()
try:
    sys.__stdout__.write(
        "[Console Cleanup] active; ComfyRegistry progress hidden by default. "
        "Configure it from the Console Cleanup sidebar.\n"
    )
except Exception:
    pass
