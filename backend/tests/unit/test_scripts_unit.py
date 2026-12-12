"""Guards on the CLI scripts (no database needed)."""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.scripts import seed


def test_seed_refuses_to_run_outside_development(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        seed, "settings", SimpleNamespace(is_development=False, ENVIRONMENT="production")
    )

    def _no_db() -> None:
        raise AssertionError("must not open a DB session")

    monkeypatch.setattr(seed, "SessionLocal", _no_db)
    with caplog.at_level(logging.ERROR, logger="app.scripts.seed"):
        with pytest.raises(SystemExit) as exc:
            seed.main([])
    assert exc.value.code == 1
    assert "Refusing to seed" in caplog.text


def test_seed_runs_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    session = SimpleNamespace(closed=False)
    session.close = lambda: setattr(session, "closed", True)
    calls: list[object] = []
    monkeypatch.setattr(
        seed, "settings", SimpleNamespace(is_development=True, ENVIRONMENT="development")
    )
    monkeypatch.setattr(seed, "SessionLocal", lambda: session)
    monkeypatch.setattr(seed, "seed", lambda db: calls.append(db) or True)
    seed.main([])
    assert calls == [session] and session.closed


def test_seed_owner_email_is_allowed_outside_development(monkeypatch: pytest.MonkeyPatch) -> None:
    session = MagicMock()
    calls: list[str] = []
    monkeypatch.setattr(
        seed, "settings", SimpleNamespace(is_development=False, ENVIRONMENT="production")
    )
    monkeypatch.setattr(seed, "SessionLocal", lambda: session)
    monkeypatch.setattr(seed, "seed_for_owner", lambda db, email: calls.append(email) or True)
    seed.main(["--owner-email", "admin@example.com"])
    assert calls == ["admin@example.com"]
    session.close.assert_called_once()


def test_seed_owner_email_unknown_user_exits_1(monkeypatch: pytest.MonkeyPatch) -> None:
    session = MagicMock()

    def _missing(db: object, email: str) -> bool:
        raise ValueError(f"No user with email {email!r}")

    monkeypatch.setattr(seed, "SessionLocal", lambda: session)
    monkeypatch.setattr(seed, "seed_for_owner", _missing)
    with pytest.raises(SystemExit) as exc:
        seed.main(["--owner-email", "ghost@example.com"])
    assert exc.value.code == 1
    session.rollback.assert_called_once()
