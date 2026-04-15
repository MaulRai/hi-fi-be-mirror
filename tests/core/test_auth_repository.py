from unittest.mock import MagicMock

from core.repository.auth_repository import AuthRepository


def _build_repo_with_connection(connection: MagicMock) -> AuthRepository:
    return AuthRepository(connection)


def test_get_user_by_email_returns_first_row_when_found():
    connection = MagicMock()
    connection.execute_query.return_value = [
        {
            "id": 1,
            "email": "admin@example.com",
            "password_hash": "hash",
            "role": "admin",
        }
    ]
    repository = _build_repo_with_connection(connection)

    user = repository.get_user_by_email("admin@example.com")

    assert user is not None
    assert user["email"] == "admin@example.com"
    connection.execute_query.assert_called_once_with(
        "SELECT id, email, password_hash, role FROM users WHERE email = %s LIMIT 1",
        ("admin@example.com",),
    )


def test_get_user_by_email_returns_none_when_not_found():
    connection = MagicMock()
    connection.execute_query.return_value = []
    repository = _build_repo_with_connection(connection)

    user = repository.get_user_by_email("missing@example.com")

    assert user is None


def test_get_user_by_id_returns_first_row_when_found():
    connection = MagicMock()
    connection.execute_query.return_value = [
        {
            "id": 7,
            "email": "admin@example.com",
            "password_hash": "hash",
            "role": "admin",
        }
    ]
    repository = _build_repo_with_connection(connection)

    user = repository.get_user_by_id(7)

    assert user is not None
    assert user["id"] == 7
    connection.execute_query.assert_called_once_with(
        "SELECT id, email, password_hash, role FROM users WHERE id = %s LIMIT 1",
        (7,),
    )


def test_get_user_by_id_returns_none_when_not_found():
    connection = MagicMock()
    connection.execute_query.return_value = []
    repository = _build_repo_with_connection(connection)

    user = repository.get_user_by_id(42)

    assert user is None


def test_get_recent_failed_attempt_summary_returns_default_when_empty():
    connection = MagicMock()
    connection.execute_query.return_value = []
    repository = _build_repo_with_connection(connection)

    summary = repository.get_recent_failed_attempt_summary("admin@example.com", 60)

    assert summary == {"failed_count": 0, "latest_attempted_at": None}


def test_get_recent_failed_attempt_summary_returns_query_result():
    connection = MagicMock()
    connection.execute_query.return_value = [
        {"failed_count": 2, "latest_attempted_at": "2026-04-12T00:00:00Z"}
    ]
    repository = _build_repo_with_connection(connection)

    summary = repository.get_recent_failed_attempt_summary("admin@example.com", 60)

    assert summary["failed_count"] == 2


def test_record_failed_attempt_executes_insert_query():
    connection = MagicMock()
    repository = _build_repo_with_connection(connection)

    repository.record_failed_attempt(
        "admin@example.com",
        client_ip="127.0.0.1",
        user_id=7,
        failure_reason="invalid_credentials",
    )

    query_arg, params_arg = connection.execute_query.call_args[0]
    assert "INSERT INTO login_attempts" in query_arg
    assert params_arg == ("admin@example.com", "127.0.0.1", 7, "invalid_credentials")


def test_clear_recent_failed_attempts_executes_delete_query():
    connection = MagicMock()
    repository = _build_repo_with_connection(connection)

    repository.clear_recent_failed_attempts("admin@example.com", 60)

    query_arg, params_arg = connection.execute_query.call_args[0]
    assert "DELETE FROM login_attempts" in query_arg
    assert params_arg == ("admin@example.com", 60)
