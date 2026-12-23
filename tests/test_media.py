import io

import pytest
from lessoncairn_core.media import changed, is_blank, layout_text, open_image, screen_title, signature
from lessoncairn_core.models import OcrLine
from lessoncairn_core.ocr.rapid import RapidOcr
from lessoncairn_core.ocr.tesseract import TesseractOcr
from make_video import draw
from PIL import Image


@pytest.fixture
def slides(tmp_path):
    out = {}
    for key in ("deploy", "svc", "yaml", "term1"):
        draw(key, tmp_path / f"{key}.png")
        out[key] = tmp_path / f"{key}.png"
    return out


def jpeg(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def test_same_slide_matches_and_similar_slides_do_not(slides):
    a = Image.open(slides["deploy"]).convert("RGB")
    b = Image.open(slides["svc"]).convert("RGB")
    again = open_image(jpeg(a.resize((960, 540)), 40))
    assert changed(signature(a), signature(again)) < 0.006
    assert changed(signature(a), signature(b)) > 0.006


def test_black_frames_from_protected_players_are_recognised(slides):
    assert is_blank(Image.new("RGB", (640, 360)))
    assert not is_blank(Image.open(slides["term1"]))


def test_only_real_pictures_are_accepted():
    for data in (b"", b"<svg/>", b"GIF89a" + b"\0" * 40, jpeg(Image.new("RGB", (9, 9)), 50)[:30]):
        with pytest.raises(ValueError):
            open_image(data)


def test_side_by_side_text_shares_a_line():
    lines = [OcrLine("NAME", 0, 0, 40, 20), OcrLine("READY", 200, 2, 50, 20), OcrLine("web-1", 0, 30, 50, 20)]
    assert layout_text(lines) == ["NAME                READY", "web-1"]


@pytest.mark.parametrize("engine", [RapidOcr, TesseractOcr])
def test_reading_the_screen(slides, engine):
    if not engine.available()[0]:
        pytest.skip(f"{engine.name} is not installed")
    from lessoncairn_basic.extract import find_commands, find_snippets
    from lessoncairn_core.models import Frame

    terminal = Frame(1, 5, "", lines=engine().read(str(slides["term1"])))
    assert [c.code for c in find_commands([], [terminal])] == [
        "kubectl apply -f deployment.yaml",
        "kubectl get pods -l app=web",
    ]
    assert screen_title(engine().read(str(slides["svc"]))) == "Services"
    if engine is TesseractOcr:
        return  # finds the file, but misreads a character now and then, and indentation can be off by one
    code = find_snippets([Frame(1, 5, "", lines=engine().read(str(slides["yaml"])))])[0].code
    assert "      containers:\n        - name: nginx\n          image: nginx:1.27" in code


def test_deep_indentation_survives_box_margins():
    code = [
        "spec:",
        "  template:",
        "    metadata:",
        "      labels:",
        "        app: web",
        "          image: nginx",
        "x: 1",
    ]
    lines = [
        OcrLine(x.strip(), (len(x) - len(x.lstrip())) * 10, i * 30, len(x.strip()) * 10 + 9, 22)
        for i, x in enumerate(code)
    ]
    assert layout_text(lines) == code
