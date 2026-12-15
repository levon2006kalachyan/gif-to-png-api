import io
import sys
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from src.api import server
from src.api.server import APIHandler


@pytest.fixture
def handler():
    instance = object.__new__(APIHandler)

    instance.headers = {}
    instance.rfile = io.BytesIO()
    instance.wfile = io.BytesIO()

    instance.storage = Mock()
    instance.worker = None
    instance.asynchronous_queue = True

    instance.send_xml = Mock()
    instance.send_response = Mock()
    instance.send_header = Mock()
    instance.end_headers = Mock()

    instance.path = "/api/health"

    return instance


# ============================================================
# AUTHENTICATION
# ============================================================

def test_unauthorized(handler):
    assert handler.authenticate() is False

    handler.send_response.assert_called_once_with(401)

    assert b"Unauthorized" in handler.wfile.getvalue()


@pytest.mark.parametrize(
    "method",
    ["do_GET", "do_POST", "do_PATCH"],
)
def test_unauthorized_methods(handler, method):
    handler.authenticate = Mock(return_value=False)

    getattr(handler, method)()

    handler.authenticate.assert_called_once()
    handler.send_xml.assert_not_called()


# ============================================================
# XML VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "length, message",
    [
        ("invalid", "Invalid Content-Length"),
        ("0", "Invalid XML body length"),
        ("-1", "Invalid XML body length"),
        (
            str(server.MAX_XML_BODY_SIZE + 1),
            "Invalid XML body length",
        ),
    ],
)
def test_invalid_xml_length(handler, length, message):
    handler.headers["Content-Length"] = length

    with pytest.raises(ValueError, match=message):
        handler.get_xml_body()


def test_invalid_xml_body(handler):
    body = b"<invalid"

    handler.headers["Content-Length"] = str(len(body))
    handler.rfile = io.BytesIO(body)

    with pytest.raises(
        ValueError,
        match="Invalid XML body",
    ):
        handler.get_xml_body()


def test_empty_xml_field(handler):
    body = b"<data><tags /></data>"

    handler.headers["Content-Length"] = str(len(body))
    handler.rfile = io.BytesIO(body)

    assert handler.get_xml_body() == {"tags": ""}


@pytest.mark.parametrize(
    "method, path",
    [
        ("patch_session", "/api/session-edit/1"),
        (
            "patch_instruction",
            "/api/instruction-edit/1",
        ),
    ],
)
def test_patch_invalid_xml(handler, method, path):
    handler.get_xml_body = Mock(
        side_effect=ValueError("Invalid XML body")
    )

    getattr(handler, method)(path)

    handler.send_xml.assert_called_once_with(
        400,
        "error",
        "Invalid XML body",
    )


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"invalid": "value"},
    ],
)
def test_patch_invalid_instruction_fields(
    handler,
    changes,
):
    handler.get_xml_body = Mock(
        return_value=changes
    )

    handler.patch_instruction(
        "/api/instruction-edit/1"
    )

    handler.send_xml.assert_called_once_with(
        400,
        "error",
        "Invalid instruction fields",
    )


# ============================================================
# ASYNCHRONOUS QUEUE
# ============================================================

def test_instruction_is_queued(handler):
    handler.storage.add_instruction.return_value = {
        "id": 1,
        "argument": "example.gif",
        "session": 1,
        "tags": "test",
    }

    with patch(
        "src.api.server.create_logger"
    ) as create_logger:
        handler.post_instruction_add(
            {
                "session": "1",
                "argument": "example.gif",
                "tags": "test",
            }
        )

    args = handler.send_xml.call_args.args

    assert args[:3] == (
        200,
        "success",
        "Instruction created",
    )

    assert args[3]["stage"] == "pending"
    assert "completion_id" not in args[3]

    handler.storage.add_instruction.assert_called_once_with(
        session_id=1,
        argument="example.gif",
        tags="test",
    )

    create_logger.return_value.info.assert_called_once()


def test_worker_unavailable(handler):
    handler.asynchronous_queue = False
    handler.worker = None

    handler.storage.add_instruction.return_value = {
        "id": 1
    }

    handler.post_instruction_add(
        {
            "session": "1",
            "argument": "example.gif",
        }
    )

    handler.send_xml.assert_called_once_with(
        503,
        "error",
        "Worker unavailable",
    )


# ============================================================
# SSE ROUTING AND VALIDATION
# ============================================================

def test_sse_route(handler):
    handler.authenticate = Mock(return_value=True)
    handler.get_instruction_events = Mock()

    handler.path = "/api/instruction-events/1"

    handler.do_GET()

    handler.get_instruction_events.assert_called_once_with(
        "/api/instruction-events/1"
    )


def test_sse_invalid_instruction_id(handler):
    handler.get_instruction_events(
        "/api/instruction-events/invalid"
    )

    handler.send_xml.assert_called_once_with(
        400,
        "error",
        "Invalid instruction id",
    )


def test_sse_instruction_not_found(handler):
    handler.storage.get_instruction.return_value = None

    handler.get_instruction_events(
        "/api/instruction-events/1"
    )

    handler.send_xml.assert_called_once_with(
        404,
        "error",
        "Instruction not found",
    )


# ============================================================
# SSE EVENTS
# ============================================================

def parse_events(raw):
    result = []

    for block in raw.decode("utf-8").split("\n\n"):
        event = None
        payload = None

        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[6:].strip()

            elif line.startswith("data:"):
                payload = json.loads(
                    line[5:].strip()
                )

        if event is not None:
            result.append((event, payload))

    return result


@pytest.mark.parametrize(
    "terminal_stage",
    ["completed", "failed"],
)
def test_sse_status_transitions(
    handler,
    terminal_stage,
):
    completion = {
        "id": 1,
        "instruction": 1,
        "stage": terminal_stage,
        "result": "result.png",
        "failure": "",
    }

    handler.storage.get_instruction.return_value = {
        "id": 1
    }

    handler.storage.scan_completions.side_effect = [
        [],
        [],
        [completion],
    ]

    with patch("src.api.server.sse_time") as clock:
        clock.monotonic.return_value = 0

        handler.get_instruction_events(
            "/api/instruction-events/1"
        )

    raw = handler.wfile.getvalue()
    events = parse_events(raw)

    assert len(events) == 2

    assert events[0][0] == "status"
    assert events[0][1]["stage"] == "pending"

    assert events[1] == ("status", completion)

    assert b": heartbeat" in raw
    assert handler.close_connection is True

    handler.send_response.assert_called_once_with(200)

    handler.send_header.assert_any_call(
        "Content-Type",
        "text/event-stream; charset=utf-8",
    )


def test_sse_timeout(handler):
    handler.storage.get_instruction.return_value = {
        "id": 1
    }

    with patch("src.api.server.sse_time") as clock:
        clock.monotonic.side_effect = [
            0,
            301,
        ]

        handler.get_instruction_events(
            "/api/instruction-events/1"
        )

    events = parse_events(
        handler.wfile.getvalue()
    )

    assert len(events) == 1
    assert events[0][1]["stage"] == "timeout"


@pytest.mark.parametrize(
    "error",
    [
        BrokenPipeError,
        ConnectionResetError,
        ConnectionAbortedError,
    ],
)
def test_sse_client_disconnected(handler, error):
    handler.storage.get_instruction.return_value = {
        "id": 1
    }

    handler.storage.scan_completions.return_value = []

    handler.wfile = Mock()
    handler.wfile.write.side_effect = error

    handler.get_instruction_events(
        "/api/instruction-events/1"
    )

    handler.wfile.write.assert_called_once()


def test_send_sse_event(handler):
    handler.send_sse_event(
        "status",
        {"stage": "completed"},
    )

    events = parse_events(
        handler.wfile.getvalue()
    )

    assert events == [
        (
            "status",
            {"stage": "completed"},
        )
    ]


# ============================================================
# COMMAND LINE ARGUMENTS
# ============================================================

def test_parse_arguments_defaults(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "server",
            "--username", "admin",
            "--password", "admin123",
        ],
    )

    args = server.parse_arguments()

    assert args.host == "127.0.0.1"
    assert args.port == 8765
    assert args.interval == 1.0
    assert args.db == "gif_to_png.db"
    assert args.test_mode is False


def test_parse_arguments_custom(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "server",
            "--username", "user",
            "--password", "password",
            "--host", "localhost",
            "--port", "9000",
            "--interval", "0.1",
            "--db", "test.db",
            "--test-mode",
        ],
    )

    args = server.parse_arguments()

    assert args.host == "localhost"
    assert args.port == 9000
    assert args.interval == 0.1
    assert args.db == "test.db"
    assert args.test_mode is True


@pytest.mark.parametrize(
    "interval",
    ["0", "-1"],
)
def test_parse_invalid_interval(
    monkeypatch,
    interval,
):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "server",
            "--username", "admin",
            "--password", "admin123",
            "--interval", interval,
        ],
    )

    with pytest.raises(SystemExit) as error:
        server.parse_arguments()

    assert error.value.code == 2


# ============================================================
# SERVER LIFECYCLE
# ============================================================

@pytest.mark.parametrize(
    "interrupted, alive",
    [
        (False, False),
        (True, False),
        (True, True),
    ],
)
def test_server_main(
    monkeypatch,
    interrupted,
    alive,
):
    args = SimpleNamespace(
        username="admin",
        password="admin123",
        host="127.0.0.1",
        port=8765,
        db="test.db",
        interval=0.1,
        test_mode=True,
    )

    storage = Mock()
    http_server = Mock()
    stop_event = Mock()
    process = Mock()

    process.pid = 12345
    process.is_alive.return_value = alive

    if interrupted:
        http_server.serve_forever.side_effect = (
            KeyboardInterrupt
        )

    for name in (
        "username",
        "password",
        "storage",
        "worker",
        "asynchronous_queue",
    ):
        monkeypatch.setattr(
            APIHandler,
            name,
            getattr(APIHandler, name),
        )

    monkeypatch.setattr(
        server,
        "parse_arguments",
        Mock(return_value=args),
    )

    monkeypatch.setattr(
        server,
        "SQLiteStorage",
        Mock(return_value=storage),
    )

    monkeypatch.setattr(
        server,
        "ThreadingHTTPServer",
        Mock(return_value=http_server),
    )

    monkeypatch.setattr(
        server.multiprocessing,
        "Event",
        Mock(return_value=stop_event),
    )

    monkeypatch.setattr(
        server.multiprocessing,
        "Process",
        Mock(return_value=process),
    )

    server.main()

    process.start.assert_called_once()

    http_server.serve_forever.assert_called_once()

    stop_event.set.assert_called_once()

    process.join.assert_any_call(timeout=65)

    if alive:
        process.terminate.assert_called_once()
        process.join.assert_any_call()
    else:
        process.terminate.assert_not_called()

    http_server.server_close.assert_called_once()
    storage.close.assert_called_once()

    assert APIHandler.asynchronous_queue is True
    assert APIHandler.worker is None
