"""Privacy rule for model providers, enforced in code rather than by habit."""
from engine.core.contracts import DataClass

LOCAL = frozenset({"ollama", "in_process"})  # in_process: weights loaded from disk by this program.
CLOUD = frozenset({"groq", "gemini", "kaggle", "colab"})


class PrivacyError(PermissionError):
    pass


def check_provider(provider: str, data_class: DataClass) -> None:
    """Raise unless this provider may receive this class of data."""
    if provider in LOCAL:
        return
    if provider not in CLOUD:
        raise PrivacyError(f"unknown provider: {provider}")
    if data_class not in (DataClass.PUBLIC, DataClass.SYNTHETIC):
        raise PrivacyError(f"{provider} may not receive {data_class} data")
