import io
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

from src.api.server import APIHandler
from src.api.sqlite_storage import SQLiteStorage
from src.api import storage as storage_module


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"invalid": "value"},
    ],
)
def test_invalid_session_fields(changes):
    handler = object.__new__(APIHandler)

    handler.storage = Mock()
    handler.send_xml = Mock()
    handler.get_xml_body = Mock(return_value=changes)

    handler.patch_session("/api/session-edit/1")

    handler.send_xml.assert_called_once_with(
        400,
        "error",
        "Invalid session fields",
    )

    handler.storage.edit_session.assert_not_called()


def test_server_module_entrypoint():
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.api.server",
            "--help",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert process.returncode == 0
    assert "--interval" in process.stdout
    assert "--db" in process.stdout


def test_sqlite_default_database(tmp_path, monkeypatch):
    database = tmp_path / "default.db"

    monkeypatch.setattr(
        "src.api.sqlite_storage.DEFAULT_DB_PATH",
        database,
    )

    storage = SQLiteStorage()

    try:
        assert database.is_file()
    finally:
        storage.close()


def test_sqlite_pending_instructions(tmp_path):
    storage = SQLiteStorage(
        tmp_path / "pending.db"
    )

    try:
        session = storage.add_session(
            locale="ru",
            user_agent="coverage-test",
        )

        session_id = session["id"]

        pending = storage.add_instruction(
            session_id=session_id,
            argument="pending.gif",
            tags="pending",
        )

        completed = storage.add_instruction(
            session_id=session_id,
            argument="completed.gif",
            tags="completed",
        )

        failed = storage.add_instruction(
            session_id=session_id,
            argument="failed.gif",
            tags="failed",
        )

        another = storage.add_instruction(
            session_id=session_id,
            argument="another.gif",
            tags="pending",
        )

        storage.add_completion(
            instruction_id=completed["id"],
            result="result.png",
            stage="completed",
            failure="",
            cache_hit=0,
            duration=100,
        )

        storage.add_completion(
            instruction_id=failed["id"],
            result="",
            stage="failed",
            failure="Conversion error",
            cache_hit=0,
            duration=50,
        )

        result = storage.scan_pending_instructions(-1)

        assert [
            item["id"] for item in result
        ] == [
            pending["id"],
            another["id"],
        ]

        assert storage.scan_pending_instructions(
            9999999999
        ) == []

    finally:
        storage.close()


def create_memory_storage():
    for name in (
        "MemoryStorage",
        "InMemoryStorage",
        "Storage",
    ):
        cls = getattr(storage_module, name, None)

        if isinstance(cls, type):
            return cls()

    raise AssertionError(
        "Memory storage class not found"
    )


def test_memory_get_existing_instruction():
    storage = create_memory_storage()

    session = storage.add_session(
        locale="ru",
        user_agent="test",
    )

    instruction = storage.add_instruction(
        session_id=session["id"],
        argument="example.gif",
        tags="test",
    )

    assert storage.get_instruction(
        instruction["id"]
    ) == instruction


def test_memory_edit_missing_completion():
    storage = create_memory_storage()

    assert storage.edit_completion(
        999999,
        stage="completed",
    ) is None


def get_report_method(storage):
    import inspect

    for name, method in inspect.getmembers(
        type(storage),
        predicate=inspect.isfunction,
    ):
        source = inspect.getsource(method)

        if (
            "cutoff" in source
            and "completion" in source
            and "report" in source
        ):
            return getattr(storage, name)

    raise AssertionError(
        "Completion report method not found"
    )


def test_memory_report_missing_instruction():
    storage = create_memory_storage()

    session = storage.add_session(
        locale="ru",
        user_agent="test",
    )

    instruction = storage.add_instruction(
        session_id=session["id"],
        argument="example.gif",
        tags="test",
    )

    storage.add_completion(
        instruction_id=instruction["id"],
        result="result.png",
        stage="completed",
        failure="",
        cache_hit=0,
        duration=100,
    )

    del storage.instructions[instruction["id"]]

    assert get_report_method(storage)() == []


def test_memory_report_old_instruction():
    storage = create_memory_storage()

    with patch(
        "src.api.storage.time",
        return_value=1000,
    ):
        session = storage.add_session(
            locale="ru",
            user_agent="test",
        )

        instruction = storage.add_instruction(
            session_id=session["id"],
            argument="old.gif",
            tags="old",
        )

        storage.add_completion(
            instruction_id=instruction["id"],
            result="result.png",
            stage="completed",
            failure="",
            cache_hit=0,
            duration=100,
        )

    with patch(
        "src.api.storage.time",
        return_value=2000,
    ):
        assert get_report_method(storage)() == []
