"""模型端点的环境变量契约：变量名只此一处定义。"""

from __future__ import annotations

MODEL_BASE_URL = "MY_OPENAI_PROXY_URL"
MODEL_API_KEY = "MY_OPENAI_API_KEY"
MODEL_NAME = "MY_OPENAI_MODEL_NAME"

REASONING_EFFORT = "MY_REASONING_EFFORT"
REASONING_EFFORTS: tuple[str, ...] = ("low", "medium", "high", "xhigh", "max", "none")
DEFAULT_REASONING_EFFORT = "low"

REQUIRED_MODEL_VARS: tuple[str, ...] = (MODEL_BASE_URL, MODEL_API_KEY, MODEL_NAME)
