from app.security import hash_password, verify_password


def test_password_hash_and_verify():
    encoded = hash_password("a-long-test-password")
    assert encoded != "a-long-test-password"
    assert verify_password("a-long-test-password", encoded)
    assert not verify_password("wrong-password", encoded)


def test_password_requires_minimum_length():
    import pytest
    with pytest.raises(ValueError):
        hash_password("short")
