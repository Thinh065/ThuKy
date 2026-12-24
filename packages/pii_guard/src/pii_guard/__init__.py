"""PII Guard – phát hiện, che và khôi phục dữ liệu cá nhân tiếng Việt trước khi gọi LLM."""

from pii_guard.detector import detect_pii
from pii_guard.types import MaskResult, PiiKind, PiiMatch, PiiVault
from pii_guard.vault import mask_text, unmask_data, unmask_text

__all__ = [
    "MaskResult",
    "PiiKind",
    "PiiMatch",
    "PiiVault",
    "detect_pii",
    "mask_text",
    "unmask_data",
    "unmask_text",
]
__version__ = "0.1.0"
