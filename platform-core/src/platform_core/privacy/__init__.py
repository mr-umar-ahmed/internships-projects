"""Privacy and de-identification utilities."""

from platform_core.privacy.scrubber import (
    KAnonymityReport,
    check_k_anonymity,
    pseudonymize_columns,
    scrub_pii_text,
)

__all__ = [
    "KAnonymityReport",
    "check_k_anonymity",
    "pseudonymize_columns",
    "scrub_pii_text",
]
