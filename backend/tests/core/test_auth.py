import pytest

from app.core.auth import (
    DUMMY_HASH,
    WeakPassword,
    hash_password,
    sha256_hex,
    student_id_for,
    verify_password,
)


def test_hash_then_verify():
    stored = hash_password("fake-password-1")
    assert verify_password("fake-password-1", stored)
    assert not verify_password("fake-password-2", stored)


def test_hash_never_contains_the_password_and_salts_differ():
    first, second = hash_password("fake-password-1"), hash_password("fake-password-1")
    assert "fake-password-1" not in first
    assert first != second  # a new random salt each time
    assert first.startswith("scrypt$")


def test_short_password_is_refused():
    with pytest.raises(WeakPassword):
        hash_password("short")


@pytest.mark.parametrize("stored", ["", "not-a-hash", "md5$1$2$3$abc$def", "scrypt$x$8$1$a$b"])
def test_malformed_hash_never_matches(stored):
    assert not verify_password("fake-password-1", stored)


def test_dummy_hash_matches_nothing_typed():
    assert not verify_password("fake-password-1", DUMMY_HASH)


def test_student_id_is_opaque_and_stable():
    assert student_id_for("c2c-0001") == student_id_for("c2c-0001")
    assert "c2c-0001" not in student_id_for("c2c-0001") and len(student_id_for("c2c-0001")) == 32
    assert student_id_for("c2c-0001") != student_id_for("c2c-0002")


def test_sha256_hex_is_one_way_shape():
    assert len(sha256_hex("code-1")) == 64 and "code-1" not in sha256_hex("code-1")
