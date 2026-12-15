import io
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from src.converter import convert_gif_to_png, main


def create_gif(path):
    Image.new(
        "RGB",
        (20, 20),
        "red",
    ).save(path, format="GIF")

    return path


def test_same_input_and_output(tmp_path):
    source = create_gif(tmp_path / "source.gif")

    with pytest.raises(ValueError):
        convert_gif_to_png(
            str(source),
            str(source),
        )


def test_wrong_image_format(tmp_path):
    source = tmp_path / "fake.gif"

    Image.new(
        "RGB",
        (20, 20),
        "blue",
    ).save(source, format="PNG")

    with pytest.raises(ValueError):
        convert_gif_to_png(
            str(source),
            str(tmp_path / "result.png"),
        )


@pytest.mark.parametrize(
    "input_data",
    [
        "",
        "\n",
        "source.gif\n",
        "source.gif\n\n",
    ],
)
def test_cli_empty_arguments(
    monkeypatch,
    capsys,
    input_data,
):
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(input_data),
    )

    assert main() == 1

    captured = capsys.readouterr()

    assert "ERROR:" in captured.err


def test_cli_missing_file(
    tmp_path,
    monkeypatch,
    capsys,
):
    source = tmp_path / "missing.gif"
    result = tmp_path / "result.png"

    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            f"{source}\n{result}\n"
        ),
    )

    assert main() == 1
    assert "ERROR:" in capsys.readouterr().err
    assert not result.exists()


def test_cli_invalid_gif(
    tmp_path,
    monkeypatch,
    capsys,
):
    source = tmp_path / "broken.gif"
    source.write_bytes(b"not an image")

    result = tmp_path / "result.png"

    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            f"{source}\n{result}\n"
        ),
    )

    assert main() == 1
    assert "ERROR:" in capsys.readouterr().err


def test_cli_success(
    tmp_path,
    monkeypatch,
    capsys,
):
    source = create_gif(
        tmp_path / "source.gif"
    )

    result = tmp_path / "nested" / "result.png"

    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            f'"{source}"\n"{result}"\n'
        ),
    )

    assert main() == 0
    assert "SUCCESS:" in capsys.readouterr().out
    assert result.is_file()

    with Image.open(source) as gif:
        with Image.open(result) as png:
            assert png.format == "PNG"
            assert gif.size == png.size

            assert ImageChops.difference(
                gif.convert("RGB"),
                png.convert("RGB"),
            ).getbbox() is None


def test_cli_module_entrypoint(tmp_path):
    source = create_gif(
        tmp_path / "source.gif"
    )

    result = tmp_path / "result.png"

    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.converter",
        ],
        input=f"{source}\n{result}\n",
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert process.returncode == 0
    assert "SUCCESS:" in process.stdout
    assert result.is_file()


def test_cli_module_failure(tmp_path):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.converter",
        ],
        input="\n",
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert process.returncode == 1
    assert "ERROR:" in process.stderr
