import asyncio
import io
import json
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import pytest

from src.api.client import APIClient


@pytest.fixture
def client():
    return APIClient()


def make_response(lines, content_type="text/event-stream"):
    response = io.BytesIO(lines)
    response.headers = {"Content-Type": content_type}
    return response


def test_invalid_xml(client):
    with pytest.raises(ValueError, match="Invalid XML response"):
        client._parse_response(200, b"<invalid")


def test_request_connection_error(client):
    with patch(
        "src.api.client.urlopen",
        side_effect=URLError("Connection refused"),
    ):
        with pytest.raises(ConnectionError):
            client.post_session_add()


def test_sse_events(client):
    response = make_response(
        b": heartbeat\n\n"
        b"event: status\n"
        b'data: {"stage": "pending"}\n\n'
        b'data: {"stage": "completed",\n'
        b'data: "result": "result.png"}\n\n'
    )

    with patch(
        "src.api.client.urlopen",
        return_value=response,
    ) as urlopen:
        events = list(client.iter_instruction_events(1))

    assert events == [
        {
            "event": "status",
            "data": {"stage": "pending"},
        },
        {
            "event": "message",
            "data": {
                "stage": "completed",
                "result": "result.png",
            },
        },
    ]

    request = urlopen.call_args.args[0]

    assert request.full_url.endswith(
        "/api/instruction-events/1"
    )

    assert request.get_header("Accept") == "text/event-stream"

    assert request.get_header(
        "Authorization"
    ) == client.authorization


def test_sse_invalid_content_type(client):
    response = make_response(
        b"invalid",
        "application/xml",
    )

    with patch(
        "src.api.client.urlopen",
        return_value=response,
    ):
        with pytest.raises(
            ValueError,
            match="Invalid SSE response",
        ):
            list(client.iter_instruction_events(1))


def test_sse_http_error(client):
    error = HTTPError(
        "http://localhost",
        404,
        "Not found",
        {},
        None,
    )

    with patch(
        "src.api.client.urlopen",
        side_effect=error,
    ):
        with pytest.raises(
            RuntimeError,
            match="SSE HTTP error: 404",
        ):
            list(client.iter_instruction_events(1))


def test_sse_connection_error(client):
    with patch(
        "src.api.client.urlopen",
        side_effect=URLError("Unavailable"),
    ):
        with pytest.raises(
            ConnectionError,
            match="Cannot connect to SSE",
        ):
            list(client.iter_instruction_events(1))


def test_sse_empty_stream(client):
    with patch(
        "src.api.client.urlopen",
        return_value=make_response(b""),
    ):
        assert list(client.iter_instruction_events(1)) == []


def event_stream(*payloads):
    for payload in payloads:
        yield {
            "event": "status",
            "data": payload,
        }


def test_wait_completed(client):
    completed = {
        "stage": "completed",
        "result": "result.png",
    }

    with patch.object(
        client,
        "iter_instruction_events",
        return_value=event_stream(
            {"stage": "pending"},
            {"stage": "running"},
            completed,
        ),
    ):
        assert client._wait_instruction(1) == completed


@pytest.mark.parametrize(
    "payload, message",
    [
        (
            {"stage": "failed", "failure": "Invalid GIF"},
            "Invalid GIF",
        ),
        (
            {"stage": "failed", "failure": ""},
            "Conversion failed",
        ),
    ],
)
def test_wait_failed(client, payload, message):
    with patch.object(
        client,
        "iter_instruction_events",
        return_value=event_stream(payload),
    ):
        with pytest.raises(RuntimeError, match=message):
            client._wait_instruction(1)


def test_wait_timeout(client):
    with patch.object(
        client,
        "iter_instruction_events",
        return_value=event_stream(
            {"stage": "timeout"}
        ),
    ):
        with pytest.raises(
            TimeoutError,
            match="Instruction waiting timeout",
        ):
            client._wait_instruction(1)


def test_wait_closed_stream(client):
    with patch.object(
        client,
        "iter_instruction_events",
        return_value=event_stream(
            {"stage": "pending"}
        ),
    ):
        with pytest.raises(
            ConnectionError,
            match="SSE stream closed before completion",
        ):
            client._wait_instruction(1)


def test_wait_closes_stream(client):
    closed = []

    def stream():
        try:
            yield {
                "event": "status",
                "data": {
                    "stage": "completed",
                    "result": "result.png",
                },
            }
        finally:
            closed.append(True)

    with patch.object(
        client,
        "iter_instruction_events",
        return_value=stream(),
    ):
        client._wait_instruction(1)

    assert closed == [True]


def test_execute_async_success(client):
    response = {
        "http_status": 200,
        "status": "success",
        "message": "",
        "data": {"id": "42"},
    }

    completed = {
        "stage": "completed",
        "result": "result.png",
    }

    with (
        patch.object(
            client,
            "post_instruction_add",
            return_value=response,
        ) as create,
        patch.object(
            client,
            "_wait_instruction",
            return_value=completed,
        ) as wait,
    ):
        result = asyncio.run(
            client.execute_async(
                1,
                "example.gif",
                "test",
            )
        )

    assert result == completed

    create.assert_called_once_with(
        1,
        "example.gif",
        "test",
    )

    wait.assert_called_once_with(42)


@pytest.mark.parametrize(
    "http_status, status",
    [
        (400, "error"),
        (200, "error"),
    ],
)
def test_execute_async_failure(
    client,
    http_status,
    status,
):
    response = {
        "http_status": http_status,
        "status": status,
        "message": "Instruction rejected",
        "data": {},
    }

    with (
        patch.object(
            client,
            "post_instruction_add",
            return_value=response,
        ),
        patch.object(
            client,
            "_wait_instruction",
        ) as wait,
    ):
        with pytest.raises(
            RuntimeError,
            match="Instruction rejected",
        ):
            asyncio.run(
                client.execute_async(1, "example.gif")
            )

    wait.assert_not_called()
