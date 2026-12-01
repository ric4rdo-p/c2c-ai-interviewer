"""Pilot access codes. Each student gets their own code and sends it with every request.

The code is never stored or logged. Sessions are filed under a hash of it, so the database
holds an opaque student ID instead of a name, email or the code itself.
"""

import hashlib
import hmac


def student_for_code(code: str, valid_codes: frozenset[str]) -> str | None:
    """The student ID for a valid access code, or None if the code is not on the list."""
    if not code:
        return None
    matched = False
    for valid in valid_codes:  # compare against every code so timing doesn't reveal a match
        matched |= hmac.compare_digest(code.encode(), valid.encode())
    return hashlib.sha256(code.encode()).hexdigest()[:32] if matched else None
