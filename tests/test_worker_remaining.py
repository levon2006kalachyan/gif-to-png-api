from pathlib import Path
from unittest.mock import Mock

from PIL import Image, ImageChops

from src.api.worker import ConversionWorker


def test_worker_absolute_input_path(
    tmp_path,
    monkeypatch,
):
    source = tmp_path / "source.gif"

    Image.new(
        "RGB",
        (16, 16),
        "green",
    ).save(source, format="GIF")

    output_dir = tmp_path / "output"

    monkeypatch.setattr(
        "src.api.worker.OUTPUT_DIR",
        output_dir,
    )

    worker = ConversionWorker(
        Mock(),
        test_mode=False,
    )

    result = Path(
        worker._convert(
            {
                "id": 100,
                "argument": str(source.resolve()),
            },
            200,
        )
    )

    assert result.is_file()
    assert result.parent == output_dir

    with Image.open(source) as gif:
        with Image.open(result) as png:
            assert png.format == "PNG"
            assert gif.size == png.size

            assert ImageChops.difference(
                gif.convert("RGB"),
                png.convert("RGB"),
            ).getbbox() is None
