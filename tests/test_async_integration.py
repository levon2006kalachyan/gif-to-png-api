import asyncio
import threading
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from src.api.server import APIHandler
from src.api.client import APIClient
from src.api.background import BackgroundProcessor
from src.api.sqlite_storage import SQLiteStorage
from http.server import ThreadingHTTPServer


@pytest.fixture
def async_api(tmp_path, monkeypatch):
    storage = SQLiteStorage(
        tmp_path / "integration.db"
    )

    output = tmp_path / "output"

    monkeypatch.setattr(
        "src.api.worker.OUTPUT_DIR",
        output,
    )

    monkeypatch.setattr(
        APIHandler,
        "storage",
        storage,
    )

    monkeypatch.setattr(
        APIHandler,
        "username",
        "admin",
    )

    monkeypatch.setattr(
        APIHandler,
        "password",
        "admin123",
    )

    monkeypatch.setattr(
        APIHandler,
        "worker",
        None,
    )

    monkeypatch.setattr(
        APIHandler,
        "asynchronous_queue",
        True,
    )

    http_server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        APIHandler,
    )

    stop_event = threading.Event()

    processor = BackgroundProcessor(
        storage,
        interval=0.001,
        test_mode=False,
    )

    server_thread = threading.Thread(
        target=http_server.serve_forever,
        daemon=True,
    )

    background_thread = threading.Thread(
        target=processor.run,
        args=(stop_event,),
        daemon=True,
    )

    server_thread.start()
    background_thread.start()

    host, port = http_server.server_address

    client = APIClient(
        base_url=f"http://{host}:{port}",
        username="admin",
        password="admin123",
    )

    try:
        yield client, storage

    finally:
        stop_event.set()

        background_thread.join(timeout=30)

        http_server.shutdown()
        http_server.server_close()

        server_thread.join(timeout=10)

        storage.close()

        assert not background_thread.is_alive()
        assert not server_thread.is_alive()


def create_session(client):
    response = client.post_session_add(
        locale="ru",
        user_agent="integration-test",
    )

    assert response["http_status"] == 200
    assert response["status"] == "success"

    return int(response["data"]["id"])


def test_async_api_multiple_conversions(
    async_api,
    tmp_path,
):
    client, storage = async_api

    session_id = create_session(client)

    sources = []

    for index, color in enumerate(
        ("red", "green", "blue"),
        start=1,
    ):
        source = tmp_path / f"source_{index}.gif"

        Image.new(
            "RGB",
            (20 + index, 30 + index),
            color,
        ).save(source, format="GIF")

        sources.append(source)

    async def execute():
        return await asyncio.wait_for(
            asyncio.gather(
                *[
                    client.execute_async(
                        session_id,
                        str(source),
                        "integration",
                    )
                    for source in sources
                ]
            ),
            timeout=30,
        )

    results = asyncio.run(execute())

    assert len(results) == 3

    assert len({
        result["instruction"]
        for result in results
    }) == 3

    for source, completion in zip(
        sources,
        results,
    ):
        assert completion["stage"] == "completed"
        assert completion["failure"] == ""
        assert completion["duration"] >= 0

        result = Path(completion["result"])

        assert result.is_file()

        with Image.open(source) as gif:
            with Image.open(result) as png:
                assert png.format == "PNG"
                assert gif.size == png.size

                difference = ImageChops.difference(
                    gif.convert("RGB"),
                    png.convert("RGB"),
                )

                assert difference.getbbox() is None

        saved = storage.scan_completions(
            completion["instruction"]
        )

        assert len(saved) == 1
        assert saved[0]["stage"] == "completed"
        assert saved[0]["result"] == completion["result"]

    assert storage.scan_pending_instructions(-1) == []


def test_async_api_failed_conversion(
    async_api,
    tmp_path,
):
    client, storage = async_api

    session_id = create_session(client)

    missing = tmp_path / "missing.gif"

    async def execute():
        return await asyncio.wait_for(
            client.execute_async(
                session_id,
                str(missing),
                "integration-error",
            ),
            timeout=30,
        )

    with pytest.raises(RuntimeError):
        asyncio.run(execute())

    instructions = storage.scan_instructions(
        session_id
    )

    assert len(instructions) == 1

    completions = storage.scan_completions(
        instructions[0]["id"]
    )

    assert len(completions) == 1
    assert completions[0]["stage"] == "failed"
    assert completions[0]["failure"]
    assert completions[0]["result"] == ""
