import logging
import subprocess
from unittest.mock import Mock, patch, call

import pytest

from src.api.background import (
    BackgroundProcessor,
    create_logger,
    run_background,
)


@pytest.fixture
def processor():
    storage = Mock()

    with patch("src.api.background.create_logger"):
        instance = BackgroundProcessor(
            storage,
            interval=0.1,
            test_mode=True,
        )

    instance.converter = Mock()
    return instance


def test_create_logger(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    logger = logging.getLogger("background")
    old_handlers = logger.handlers[:]
    old_level = logger.level
    old_propagate = logger.propagate
    logger.handlers.clear()

    try:
        first = create_logger()
        second = create_logger()

        assert first is second
        assert first.level == logging.INFO
        assert first.propagate is False
        assert len(first.handlers) == 1

        first.info("Test journal message")

        journal = tmp_path / "journal.log"

        assert journal.exists()
        assert "Test journal message" in journal.read_text(
            encoding="utf-8"
        )
    finally:
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)

        logger.handlers.extend(old_handlers)
        logger.setLevel(old_level)
        logger.propagate = old_propagate


def test_processor_initialization(processor):
    assert processor.checked == -1
    assert processor.triggered is None
    assert processor.interval == 0.1


def test_process_instruction_success(processor):
    instruction = {
        "id": 1,
        "argument": "example.gif",
    }

    processor.converter._convert.return_value = "result.png"
    processor.storage.add_completion.return_value = {
        "id": 10,
        "stage": "completed",
    }

    result = processor.process_instruction(instruction)

    assert result["id"] == 10
    assert result["stage"] == "completed"

    processor.converter._convert.assert_called_once()

    kwargs = processor.storage.add_completion.call_args.kwargs

    assert kwargs["instruction_id"] == 1
    assert kwargs["result"] == "result.png"
    assert kwargs["stage"] == "completed"
    assert kwargs["failure"] == ""
    assert kwargs["cache_hit"] == 0
    assert kwargs["duration"] >= 0


@pytest.mark.parametrize(
    "error",
    [
        OSError("File error"),
        RuntimeError("Conversion error"),
        subprocess.TimeoutExpired("converter", 1),
    ],
)
def test_process_instruction_failure(processor, error):
    instruction = {
        "id": 2,
        "argument": "invalid.gif",
    }

    processor.converter._convert.side_effect = error
    processor.storage.add_completion.return_value = {
        "id": 11,
        "stage": "failed",
    }

    result = processor.process_instruction(instruction)

    assert result["stage"] == "failed"

    kwargs = processor.storage.add_completion.call_args.kwargs

    assert kwargs["instruction_id"] == 2
    assert kwargs["result"] == ""
    assert kwargs["stage"] == "failed"
    assert kwargs["failure"] == str(error)
    assert kwargs["cache_hit"] == 0
    assert kwargs["duration"] >= 0


def test_iteration_without_instructions(processor):
    processor.storage.scan_pending_instructions.side_effect = [
        [],
        [],
    ]

    stop_event = Mock()

    assert processor.run_iteration(stop_event) is False

    stop_event.wait.assert_called_once_with(6.0)


def test_iteration_with_multiple_instructions(processor):
    instructions = [
        {"id": 1, "timestamp": 10},
        {"id": 2, "timestamp": 11},
        {"id": 3, "timestamp": 12},
    ]

    processor.storage.scan_pending_instructions.side_effect = [
        instructions,
        [],
    ]

    processor.process_instruction = Mock()
    stop_event = Mock()

    with patch("src.api.background.time.time", return_value=100):
        result = processor.run_iteration(stop_event)

    assert result is True
    assert processor.triggered == 100
    assert processor.checked == 100

    assert processor.process_instruction.call_args_list == [
        call(instructions[0]),
        call(instructions[1]),
        call(instructions[2]),
    ]

    stop_event.wait.assert_not_called()


def test_iteration_recovers_old_instruction(processor):
    processor.checked = 100

    instruction = {
        "id": 1,
        "timestamp": 90,
    }

    processor.storage.scan_pending_instructions.side_effect = [
        [],
        [instruction],
        [instruction],
        [],
    ]

    processor.process_instruction = Mock()
    stop_event = Mock()

    with patch("src.api.background.time.time", return_value=110):
        result = processor.run_iteration(stop_event)

    assert result is True
    assert processor.checked == 110

    processor.process_instruction.assert_called_once_with(
        instruction
    )

    assert (
        processor.storage.scan_pending_instructions.call_args_list
        == [
            call(100),
            call(-1),
            call(89),
            call(-1),
        ]
    )


def test_iteration_recovers_new_pending_tasks(processor):
    instruction = {
        "id": 1,
        "timestamp": 10,
    }

    remaining = {
        "id": 2,
        "timestamp": 100,
    }

    processor.storage.scan_pending_instructions.side_effect = [
        [instruction],
        [remaining],
    ]

    processor.process_instruction = Mock()
    stop_event = Mock()

    with patch("src.api.background.time.time", return_value=100):
        result = processor.run_iteration(stop_event)

    assert result is True
    assert processor.triggered == 100
    assert processor.checked == 99

    processor.process_instruction.assert_called_once_with(
        instruction
    )


def test_iteration_recovered_instruction_disappears(processor):
    processor.checked = 100

    processor.storage.scan_pending_instructions.side_effect = [
        [],
        [{"id": 1, "timestamp": 90}],
        [],
    ]

    stop_event = Mock()

    assert processor.run_iteration(stop_event) is False
    assert processor.checked == 89

    stop_event.wait.assert_called_once_with(6.0)


def test_run_loop(processor):
    stop_event = Mock()
    stop_event.is_set.side_effect = [
        False,
        False,
        True,
    ]

    processor.run_iteration = Mock()

    processor.run(stop_event)

    assert processor.run_iteration.call_args_list == [
        call(stop_event),
        call(stop_event),
    ]


def test_run_already_stopped(processor):
    stop_event = Mock()
    stop_event.is_set.return_value = True

    processor.run_iteration = Mock()

    processor.run(stop_event)

    processor.run_iteration.assert_not_called()


def test_run_logs_stop_on_exception(processor):
    stop_event = Mock()
    stop_event.is_set.return_value = False

    processor.run_iteration = Mock(
        side_effect=RuntimeError("Unexpected error")
    )

    with pytest.raises(RuntimeError, match="Unexpected error"):
        processor.run(stop_event)

    processor.logger.info.assert_any_call(
        "Background process stopped"
    )


def test_run_background():
    stop_event = Mock()

    with (
        patch("src.api.background.SQLiteStorage") as storage_class,
        patch(
            "src.api.background.BackgroundProcessor"
        ) as processor_class,
    ):
        storage = storage_class.return_value
        processor = processor_class.return_value

        run_background(
            "test.db",
            0.1,
            True,
            stop_event,
        )

        storage_class.assert_called_once_with("test.db")

        processor_class.assert_called_once_with(
            storage,
            0.1,
            test_mode=True,
        )

        processor.run.assert_called_once_with(stop_event)
        storage.close.assert_called_once()


def test_run_background_closes_storage_on_error():
    stop_event = Mock()

    with (
        patch("src.api.background.SQLiteStorage") as storage_class,
        patch(
            "src.api.background.BackgroundProcessor"
        ) as processor_class,
    ):
        storage = storage_class.return_value

        processor_class.return_value.run.side_effect = (
            RuntimeError("Background error")
        )

        with pytest.raises(
            RuntimeError,
            match="Background error",
        ):
            run_background(
                "test.db",
                0.1,
                True,
                stop_event,
            )

        storage.close.assert_called_once()
