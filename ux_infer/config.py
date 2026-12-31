"""Evaluation settings of the paper (Section 6.1 and Appendix D.3).

Temperature and top-p can be overridden per role with environment variables,
for example TOOL_TEMPERATURE or CODE_TOP_P.
"""
import os

RUNS = 3                      # Pass@3 and Avg@3 use three complete runs per task.
MAX_QUERY_TURNS = 5           # Read-only turns before the UI, and again after it.
MAX_OUTPUT_TOKENS = 32768     # 32K output budget at every stage.
REQUEST_ATTEMPTS = 30         # Transport-level attempts for one request.
BROWSER_TIMEOUT_S = 60        # Rendering and user-simulator execution, each.
USER_MODEL = "DeepSeek-V4-Flash-0731"

# The evaluated model (Tool Agent and GUI Coder) samples at 0.7. The paper does not
# state the user-simulator temperature; 0 is the value in the submitted code.
TEMPERATURE = {"tool": 0.7, "code": 0.7, "user": 0.0}

# None leaves top-p to the serving default, as for the vLLM models in the paper.
# Set TOOL_TOP_P=1.0 and CODE_TOP_P=1.0 for hosted closed-source models.
TOP_P = {"tool": None, "code": None, "user": 1.0}

# Not specified in the paper. Long enough for a full 32K-token response.
REQUEST_TIMEOUT_S = float(os.environ.get("REQUEST_TIMEOUT_S", "600"))


def sampling(role):
    """Temperature and optional top-p for one role, after environment overrides."""
    params = {"temperature": float(os.environ.get(f"{role.upper()}_TEMPERATURE", TEMPERATURE[role]))}
    top_p = os.environ.get(f"{role.upper()}_TOP_P", TOP_P[role])
    if top_p is not None:
        params["top_p"] = float(top_p)
    return params
