"""The real extension, in a real browser, watching a real video, talking to the real server."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest
from jotalong_core import scenarios
from jotalong_core.models import Code, Cue, Note
from PIL import Image

pytestmark = pytest.mark.browser
playwright = pytest.importorskip("playwright.sync_api")

EXTENSION = Path(__file__).parent.parent / "extension"
SPEED = 8


@pytest.fixture
def browser(tmp_path_factory):
    """Launch Chromium with the extension. Extra switches can be passed in."""
    with playwright.sync_playwright() as p:
        opened = []
        own = os.environ.get("JOTALONG_TEST_CHROMIUM")  # a browser that Playwright did not install itself
        where = {"executable_path": own} if own else {"channel": "chromium"}

        def launch(*extra: str, profile: Path | None = None):
            context = p.chromium.launch_persistent_context(
                str(profile or tmp_path_factory.mktemp("profile")),
                **where,
                headless=True,
                ignore_default_args=["--mute-audio"],  # a muted browser captures silence
                args=[
                    "--headless=new",
                    f"--disable-extensions-except={EXTENSION}",
                    f"--load-extension={EXTENSION}",
                    "--host-resolver-rules=MAP *.test 127.0.0.1",
                    "--autoplay-policy=no-user-gesture-required",
                    *extra,
                ],
            )
            opened.append(context)
            worker = context.service_workers[0] if context.service_workers else context.wait_for_event("serviceworker")
            return context, worker

        yield launch
        for context in opened:
            context.close()


def course_page(title: str, captions: bool = True, src: str = "/lesson.webm") -> bytes:
    track = '<track kind="subtitles" srclang="en" src="/lesson.vtt">' if captions else ""
    return f"""<!doctype html><title>{title} | Kubernetes for Developers</title><h1>{title}</h1>
      <video id="v" src="{src}" width="960" height="540" controls>{track}</video>""".encode()


def shorter(folder: Path, video: bytes) -> bytes:
    """The first 80 seconds of the lesson."""
    import subprocess

    command = ["ffmpeg", "-v", "error", "-i", "pipe:0", "-t", "80", "-c", "copy", "-f", "webm", "-y"]
    target = folder / "short.webm"
    if not target.exists():
        subprocess.run([*command, str(target)], input=video, check=True)
    return target.read_bytes()


def get(live, path: str):
    address, token, _ = live
    request = urllib.request.Request(f"{address}/api/{path}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def wait_for(check, seconds: float = 60, what: str = "the expected state"):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.3)
    raise AssertionError(f"timed out waiting for {what}")


def pair(context, live):
    page = context.new_page()
    page.goto(f"{live[0]}/#token={live[1]}")
    page.click("#connect-extension")
    page.wait_for_selector("text=Connected. Play a lesson to begin.")
    return page


def play(page, speed: float = SPEED) -> None:
    page.evaluate("(r) => { const v = document.querySelector('video'); v.playbackRate = r; return v.play(); }", speed)


@pytest.fixture
def course(site, lesson_media):
    port, pages = site
    video, vtt = lesson_media
    pages["/lesson.webm"] = ("video/webm", video.read_bytes())
    pages["/lesson.vtt"] = ("text/vtt", vtt.read_bytes())
    pages["/learn/4"] = ("text/html", course_page("4. Deployments and Services"))
    return port, pages


def test_watching_a_lesson_produces_a_note(browser, live, course):
    live[2].config.update({"timestamps": True})
    context, _ = browser()
    dashboard = pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4?utm_source=mail")
    play(page)
    first = wait_for(lambda: get(live, "lessons"), what="the lesson to appear")
    assert first[0]["state"] == "watching"
    assert (first[0]["title"], first[0]["number"]) == ("Deployments and Services", 4)
    assert first[0]["course"] == "Kubernetes for Developers"

    lesson = wait_for(lambda: next((x for x in get(live, "lessons") if x["state"] == "done"), None), 90, "the note")
    detail = get(live, f"lessons/{lesson['id']}")
    note = detail["note"]["markdown"]
    assert "A **Pod** is the smallest unit" in note
    assert "kubectl rollout undo" in note
    assert "you watched" not in note, "the whole lesson was watched"
    assert "#jotalong-t=" in note
    assert len(detail["transcript"]) == 36
    assert 5 <= len(detail["frames"]) <= 9
    assert [p.name for p in Path(live[2].config["notes_dir"]).rglob("*.md")] == [
        "Lesson 04 - Deployments and Services.md"
    ]
    dashboard.goto(f"{live[0]}/#/lesson/{lesson['id']}")
    dashboard.wait_for_selector("h2:has-text('Test yourself')")
    dashboard.wait_for_selector(".note img")


def test_pause_seek_and_partial_watching(browser, live, course):
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 4)
    wait_for(lambda: get(live, "lessons"))
    page.wait_for_function("document.querySelector('video').currentTime > 20")
    page.evaluate("document.querySelector('video').pause()")
    page.evaluate("document.querySelector('video').currentTime = 145")
    page.evaluate("document.querySelector('video').play()")
    page.wait_for_function("document.querySelector('video').currentTime > 170")
    page.evaluate("document.querySelector('video').pause()")
    time.sleep(5)
    watched = live[2].store.watched(1)
    assert len(watched) == 2, watched
    assert watched[0][0] < 6 and 15 < watched[0][1] < 40
    assert 144 < watched[1][0] < 152 and watched[1][1] > 165
    live[2].finish(1)
    wait_for(lambda: get(live, "lessons")[0]["state"] == "done")
    note = get(live, "lessons/1")["note"]["markdown"]
    assert "**Service**" in note
    assert "rolling update" not in note.lower(), "a skipped part must not be in the notes"
    assert "you watched" in note


def test_player_in_an_iframe_uses_the_name_of_the_page(browser, live, course):
    port, pages = course
    pages["/embed"] = ("text/html", course_page("player"))
    pages["/course/pods"] = (
        "text/html",
        f"""<!doctype html><title>7. Pods | Container Basics</title><h1>Pods</h1>
        <iframe src="http://player.test:{port}/embed" width="1000" height="600" allow="autoplay"></iframe>""".encode(),
    )
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/course/pods")
    frame = next(f for f in page.frames if "player.test" in f.url)
    frame.wait_for_selector("video")
    play(frame)
    lesson = wait_for(lambda: get(live, "lessons"))[0]
    assert (lesson["title"], lesson["number"], lesson["course"]) == ("Pods", 7, "Container Basics")
    assert lesson["url"] == f"http://course.test:{port}/course/pods"
    wait_for(lambda: get(live, "lessons/1")["frames"], what="a screenshot from inside the iframe")


def test_next_lesson_on_a_single_page_site(browser, live, course):
    port, pages = course
    pages["/two.vtt"] = (
        "text/vtt",
        b"WEBVTT\n\n00:01.000 --> 00:09.000\nA volume is a folder that outlives its container.\n",
    )
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/learn/4")
    play(page)
    wait_for(lambda: get(live, "lessons"))
    page.evaluate("""() => {
      history.pushState(null, "", "/learn/5");
      document.title = "5. Volumes | Kubernetes for Developers";
      setTimeout(() => {
        const v = document.querySelector("video");
        v.innerHTML = '<track kind="subtitles" srclang="en" src="/two.vtt">';
        v.src = "/lesson.webm?second";
        v.play();
      }, 4000);
    }""")
    wait_for(lambda: len(get(live, "lessons")) == 2, what="the second lesson")
    time.sleep(6)
    by_title = {x["title"]: x["id"] for x in get(live, "lessons")}
    second = get(live, f"lessons/{by_title['Volumes']}")["transcript"]
    assert [x["text"] for x in second] == ["A volume is a folder that outlives its container."]


def test_next_lesson_that_loads_before_the_address_changes(browser, live, course):
    """The start of the next lesson must not be lost, and must not end up in the last one."""
    port, pages = course
    said = "".join(f"\n00:0{i}.000 --> 00:0{i}.900\nVolume line {i}.\n" for i in range(1, 9))
    pages["/two.vtt"] = ("text/vtt", f"WEBVTT\n{said}".encode())
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/learn/4")
    play(page, 1)
    wait_for(lambda: get(live, "lessons") and get(live, "lessons/1")["transcript"])
    page.evaluate("""() => {
      const v = document.querySelector("video");
      v.innerHTML = '<track kind="subtitles" srclang="en" src="/two.vtt">';
      v.src = "/lesson.webm?second";
      v.play();
      setTimeout(() => {
        history.pushState(null, "", "/learn/5");
        document.title = "5. Volumes | Kubernetes for Developers";
      }, 300);
    }""")
    wait_for(lambda: len(get(live, "lessons")) == 2, 6, "the second lesson, soon after it began")
    time.sleep(5)
    assert "Volume line" not in str(get(live, "lessons/1")["transcript"])
    assert get(live, "lessons/2")["transcript"][0]["text"].startswith("Volume line 1")


def test_next_lesson_in_an_iframe_that_stays(browser, live, course):
    """The player of another site cannot see the address change, and gets the captions of the next lesson at once."""
    port, pages = course
    pages["/embed"] = ("text/html", course_page("player"))
    said = "".join(f"\n00:0{i}.000 --> 00:0{i}.900\nVolume line {i}.\n" for i in range(1, 9))
    pages["/two.vtt"] = ("text/vtt", f"WEBVTT\n{said}".encode())
    pages["/learn/6"] = (
        "text/html",
        f"""<!doctype html><title>6. Pods | Container Basics</title><h1>Pods</h1>
        <iframe src="http://player.test:{port}/embed" width="1000" height="600" allow="autoplay"></iframe>""".encode(),
    )
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/learn/6")
    frame = next(f for f in page.frames if "player.test" in f.url)
    frame.wait_for_selector("video")
    play(frame, 1)
    wait_for(lambda: get(live, "lessons") and get(live, "lessons/1")["transcript"])
    time.sleep(1.5)  # not at a moment when the extension looks at the name anyway
    page.evaluate("""() => {
      history.pushState(null, "", "/learn/7");
      document.title = "7. Volumes | Container Basics";
    }""")
    frame.evaluate("""() => {
      const v = document.querySelector("video");
      v.innerHTML = '<track kind="subtitles" srclang="en" src="/two.vtt">';
      v.src = "/lesson.webm?second";
      v.play();
    }""")
    wait_for(lambda: len(get(live, "lessons")) == 2, 15, "the second lesson")
    time.sleep(5)
    assert "Volume line" not in str(live[2].store.rows("SELECT text FROM cues WHERE lesson_id = 1"))
    assert get(live, "lessons/2")["transcript"][0]["text"].startswith("Volume line 1")


def embedded(place: str, number: int, src: str = "/lesson.webm") -> str:
    """Script that puts a player into the page the way a web component does."""
    return f"""(speed) => {{
      const v = document.createElement("video");
      Object.assign(v, {{ src: "{src}", width: 960, height: 540, playbackRate: speed, id: "v{number}" }});
      v.innerHTML = '<track kind="subtitles" srclang="en" src="/lesson.vtt">';
      {place}
      v.playbackRate = speed;
      return v.play();
    }}"""


@pytest.mark.parametrize("mode", ["open", "closed"])
def test_a_player_inside_a_web_component(browser, live, course, mode):
    port, pages = course
    pages["/component"] = ("text/html", b"<!doctype html><title>9. Pods | Basics</title><my-player></my-player>")
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/component")
    page.evaluate(embedded(f'document.querySelector("my-player").attachShadow({{mode: "{mode}"}}).append(v);', 1), 4)
    lesson = wait_for(lambda: get(live, "lessons"), 15, "the lesson")[0]
    assert (lesson["title"], lesson["number"]) == ("Pods", 9)
    wait_for(lambda: get(live, "lessons/1")["transcript"], what="its captions")
    wait_for(lambda: get(live, "lessons/1")["frames"], what="a screenshot")


def test_a_player_that_is_built_again_goes_on_with_the_lesson(browser, live, course):
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 2)
    wait_for(lambda: get(live, "lessons") and live[2].store.watched(1))
    before = live[2].store.watched(1)[-1][1]
    page.evaluate(embedded('document.querySelector("video").replaceWith(v); v.currentTime = 100;', 1), 2)
    wait_for(lambda: live[2].store.watched(1)[-1][1] > 102, 20, "the new player to be followed")
    [lesson] = get(live, "lessons")
    assert lesson["state"] == "watching" and not get(live, "lessons/1")["note"], "no note in the middle of a lesson"
    assert before < 60


def test_two_videos_on_one_page_are_two_lessons(browser, live, course, tmp_path):
    """A list of videos that plays in one player, without a change of the address."""
    port, pages = course
    said = "".join(f"\n00:0{i}.000 --> 00:0{i}.900\nVolume line {i}.\n" for i in range(1, 9))
    pages["/two.vtt"] = ("text/vtt", f"WEBVTT\n{said}".encode())
    pages["/short.webm"] = ("video/webm", shorter(tmp_path, pages["/lesson.webm"][1]))
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/learn/4")
    play(page, 2)
    wait_for(lambda: get(live, "lessons") and get(live, "lessons/1")["transcript"])
    page.evaluate("""() => {
      const v = document.querySelector("video");
      v.innerHTML = '<track kind="subtitles" srclang="en" src="/two.vtt">';
      v.src = "/short.webm";
      v.playbackRate = 1;
      return v.play();
    }""")
    wait_for(lambda: len(get(live, "lessons")) == 2, 25, "the second lesson")
    time.sleep(5)
    assert {x["title"] for x in get(live, "lessons")} == {"Deployments and Services", "Deployments and Services (2)"}
    assert "Volume line" not in str(live[2].store.rows("SELECT text FROM cues WHERE lesson_id = 1"))
    assert "Volume line 1" in str(live[2].store.rows("SELECT text FROM cues WHERE lesson_id = 2"))
    assert all(b < 80 for _, b in live[2].store.watched(2))


def test_the_same_lesson_in_two_tabs_is_taken_once(browser, live, course):
    context, _ = browser()
    pair(context, live)
    first, second = context.new_page(), context.new_page()
    for page in (first, second):
        page.goto(f"http://course.test:{course[0]}/learn/4")
    play(first, 1)
    wait_for(lambda: get(live, "lessons") and live[2].store.watched(1))
    second.evaluate("() => { const v = document.querySelector('video'); v.currentTime = 150; return v.play(); }")
    time.sleep(8)
    assert all(b < 60 for _, b in live[2].store.watched(1)), "only the first tab counts"
    first.close()
    wait_for(lambda: any(b > 150 for _, b in live[2].store.watched(1)), 25, "the other tab to take over")
    assert len(get(live, "lessons")) == 1


def test_different_lessons_in_two_tabs_stay_apart(browser, live, course):
    port, pages = course
    pages["/learn/5"] = ("text/html", course_page("5. Volumes"))
    context, _ = browser()
    pair(context, live)
    for number, start in ((4, 0), (5, 150)):
        page = context.new_page()
        page.goto(f"http://course.test:{port}/learn/{number}")
        page.evaluate(
            f"() => {{ const v = document.querySelector('video'); v.currentTime = {start}; return v.play(); }}"
        )
        wait_for(lambda n=number: len(get(live, "lessons")) == n - 3, what="the lesson")
    time.sleep(8)
    ids = {x["title"]: x["id"] for x in get(live, "lessons")}
    assert all(b < 60 for _, b in live[2].store.watched(ids["Deployments and Services"]))
    assert all(a >= 149 for a, _ in live[2].store.watched(ids["Volumes"]))


def test_a_new_page_ends_the_lesson_before_and_loses_nothing(browser, live, course):
    port, pages = course
    pages["/learn/5"] = ("text/html", course_page("5. Volumes"))
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/learn/4")
    play(page, 4)
    wait_for(lambda: get(live, "lessons"))
    page.wait_for_function("document.querySelector('video').currentTime > 30")
    at = page.evaluate("document.querySelector('video').currentTime")
    page.goto(f"http://course.test:{port}/learn/5")
    time.sleep(1)
    assert live[2].store.watched(1)[-1][1] >= at - 1, "the last seconds before the page was left"
    play(page, 2)
    wait_for(lambda: get(live, "lessons/1")["note"], 20, "the note of the lesson before")


def test_a_lesson_that_ends_while_the_app_is_off_is_handed_over_later(browser, live, course):
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page)
    wait_for(lambda: get(live, "lessons"))
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")  # nothing listens there
    page.evaluate("document.querySelector('video').currentTime = 205")
    page.wait_for_function("document.querySelector('video').ended")
    time.sleep(1)
    assert get(live, "lessons")[0]["state"] == "watching"
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    wait_for(lambda: get(live, "lessons")[0]["state"] in ("done", "failed"), 60, "the end of the lesson")


def test_a_lesson_watched_while_the_app_is_off_survives_the_browser(browser, live, course, tmp_path):
    """The app never knew this lesson, and the browser is closed before the app comes back."""
    profile = tmp_path / "profile"
    context, worker = browser(profile=profile)
    pair(context, live)
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")  # nothing listens there
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 4)
    page.wait_for_function("document.querySelector('video').currentTime > 60")
    at = page.evaluate("document.querySelector('video').currentTime")
    page.close()
    time.sleep(1)
    context.close()
    assert get(live, "lessons") == []

    context, worker = browser(profile=profile)
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    [lesson] = wait_for(lambda: get(live, "lessons"), 40, "the lesson that the browser kept")
    assert lesson["title"] == "Deployments and Services"
    wait_for(lambda: live[2].store.watched(1) and live[2].store.watched(1)[-1][1] >= at - 1, 20, "all of it")
    detail = get(live, "lessons/1")
    assert "smallest unit" in str(detail["transcript"]) and detail["frames"]


def test_a_reload_while_the_app_is_off_loses_nothing(browser, live, course):
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 4)
    wait_for(lambda: get(live, "lessons"))
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")
    page.wait_for_function("document.querySelector('video').currentTime > 50")
    at = page.evaluate("document.querySelector('video').currentTime")
    page.reload()
    time.sleep(1)
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    wait_for(lambda: any(b >= at - 1 for _, b in live[2].store.watched(1)), 20, "the part that was watched meanwhile")
    assert len(live[2].store.watched(1)) == 1, "without a gap"


def test_captions_drawn_by_the_player(browser, live, course):
    port, pages = course
    pages["/drawn"] = (
        "text/html",
        course_page("Drawn captions", captions=False)
        + b"""<div class="vjs-text-track-cue"></div><script>
        const lines = ["Welcome to the lesson", "A Pod wraps one or more containers", "A Service has a stable address"];
        const v = document.querySelector("video"), box = document.querySelector(".vjs-text-track-cue");
        v.ontimeupdate = () => { box.textContent = lines[Math.floor(v.currentTime / 8) % 3]; };
        </script>""",
    )
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/drawn")
    play(page, 2)
    lines = wait_for(
        lambda: (_x := get(live, "lessons")) and (y := get(live, "lessons/1")["transcript"]) and len(y) >= 2 and y
    )
    assert lines[0]["text"] == "Welcome to the lesson"
    assert abs(lines[1]["t"] - 8) < 1.5


def test_an_advert_before_a_youtube_video_leaves_no_trace(browser, live, course):
    """The page is ours, built with the names that YouTube uses. The advert plays in the same player."""
    port, pages = course
    pages["/watch"] = (
        "text/html",
        b"""<!doctype html><title>Phishing - YouTube</title>
        <ytd-watch-metadata><h1>Phishing</h1><ytd-channel-name><a>Some Teacher</a></ytd-channel-name></ytd-watch-metadata>
        <div class="html5-video-player ad-showing"><video src="/lesson.webm" width="960" height="540"></video>
        <span class="ytp-caption-segment"></span></div><script>
        const v = document.querySelector("video"), player = v.parentElement;
        const said = ["Phishing is an attack by message", "Vishing uses the phone", "Smishing uses text messages"];
        v.ontimeupdate = () => {
          if (player.matches(".ad-showing") && v.currentTime > 16) {
            player.classList.remove("ad-showing");
            v.currentTime = 0;
          }
          const ad = player.matches(".ad-showing");
          document.querySelector("span").textContent = ad ? "Buy our shoes" : said[Math.floor(v.currentTime / 8) % 3];
        };
        </script>""",
    )
    context, _ = browser("--host-resolver-rules=MAP *.test 127.0.0.1, MAP www.youtube-nocookie.com 127.0.0.1")
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://www.youtube-nocookie.com:{port}/watch?v=abc")
    play(page, 2)
    time.sleep(4)
    assert get(live, "lessons") == [], "nothing is recorded during the advert"
    said = wait_for(lambda: get(live, "lessons") and (x := get(live, "lessons/1")["transcript"]) and len(x) >= 2 and x)
    assert "shoes" not in str(said)
    assert said[0]["text"] == "Phishing is an attack by message"
    assert get(live, "lessons")[0]["course"] == "Some Teacher"


def test_server_restart_loses_nothing(browser, live, course):
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")  # nothing listens there
    play(page, 4)
    time.sleep(6)
    assert get(live, "lessons") == []
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    lines = wait_for(lambda: (_x := get(live, "lessons")) and get(live, "lessons/1")["transcript"])
    assert lines[0]["t"] == 0
    wait_for(lambda: live[2].store.watched(1))
    assert live[2].store.watched(1)[0][0] < 6


def test_time_link_opens_at_the_moment(browser, live, course):
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4#jotalong-t=90")
    page.wait_for_function("document.querySelector('video').currentTime >= 90")
    assert "#" not in page.url


def test_course_guide_and_library(browser, live):
    from types import SimpleNamespace

    from test_course import APPLY, DEPLOYMENTS, PODS, add

    store, pipeline = live[2].store, live[2]
    pipeline.config.update({"course_guides": True})
    lesson = lambda **info: store.open_lesson({"url": "https://learn.test/1", **info})  # noqa: E731
    worker = SimpleNamespace(request_note=pipeline.request_note, drain=lambda: None)
    app = SimpleNamespace(store=store, pipeline=worker, lesson=lesson)
    add(app, "Kubernetes", 1, "Pods", PODS, [APPLY])
    add(app, "Kubernetes", 2, "Deployments", DEPLOYMENTS, [APPLY])
    context, _ = browser()
    page = pair(context, live)
    course = wait_for(lambda: next((c for c in get(live, "courses") if c["state"] == "done"), None), what="the guide")
    page.reload()
    page.click("text=Whole course")
    page.wait_for_selector("h1:has-text('Kubernetes: course guide')")
    assert page.locator("main a:has-text('1. Pods')").first.get_attribute("href").startswith("#/lesson/")
    page.click("text=Test yourself")
    page.click("text=Show the answer")
    page.click("text=Ask me again")
    while page.locator("text=You know them all").count() == 0:
        page.click("text=Show the answer")
        page.click("text=I knew it")
    page.wait_for_selector("text=needed another try")
    page.click("text=Back to the notes")
    page.get_by_role("button", name="Edit", exact=True).click()
    page.fill("textarea", "# My own guide")
    page.click("text=Save changes")
    page.wait_for_selector("h1:has-text('My own guide')")
    assert get(live, f"courses/{course['id']}")["guide"]["edited"]
    page.click("nav a:has-text('1. Pods')")
    page.wait_for_selector(".note h2")
    assert not re.search(r"\b\d\d:\d\d", page.inner_text(".note")), "no times by default"
    page.check("#look-times")
    wait_for(lambda: ":0" in page.inner_text(".note"), what="the note with times")
    page.uncheck("#look-times")
    wait_for(lambda: not re.search(r"\b\d\d:\d\d", page.inner_text(".note")), what="the note without times")
    assert not page.is_checked("#look-times")
    page.click("text=Library")
    page.click("text=Commands (2)")
    page.wait_for_selector("text=kubectl get pods")  # the tab before it has a filter too
    page.fill("main input[type=search]", "apply")
    assert page.locator(".library section").count() == 1
    assert page.locator(".library section:has-text('kubectl apply -f web.yaml')").count() == 1


def test_a_reinstalled_extension_asks_to_connect_again(browser, live):
    context, worker = browser()
    page = pair(context, live)
    worker.evaluate("chrome.storage.local.clear()")
    page.reload()
    page.wait_for_selector("h2:has-text('Connect this browser')")


def test_the_chosen_tab_stays_open_while_a_note_is_written(browser, live):
    context, _ = browser()
    page = pair(context, live)
    lesson = {"id": 7, "title": "Phishing", "course": "Security+", "state": "processing", "message": "", "number": None}
    answer = {"lesson": lesson, "note": None, "transcript": [{"t": 1, "text": "Hello"}], "frames": []}
    page.route("**/api/lessons/7", lambda route: route.fulfill(json=answer))
    page.goto(f"{live[0]}/#/lesson/7")
    for tab in ("Screenshots", "Note", "Transcript", "Note", "Screenshots"):
        page.get_by_role("tab", name=tab).click()
        page.wait_for_selector(f"[role=tab][aria-selected=true]:has-text('{tab}')")
    page.evaluate("""() => {
      window.changes = 0;
      new MutationObserver(() => window.changes++).observe(document.getElementById("view"), { childList: true });
    }""")
    page.wait_for_timeout(5000)
    assert page.evaluate("window.changes") == 0, "the page is not drawn again without news"
    answer["lesson"] = {**lesson, "state": "done"}
    answer["frames"] = [{"id": 1, "t": 3, "text": "A slide"}]
    page.wait_for_selector("[role=tab][aria-selected=true]:has-text('Screenshots (1)')")
    page.wait_for_timeout(2500)
    assert page.evaluate("window.changes") == 1


def test_a_paused_video_is_left_alone(browser, live, course):
    """Three minutes without news end a lesson, so an open but paused page must not send any."""
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 4)
    wait_for(lambda: live[2].store.watched(1), what="the first part")
    page.evaluate("document.querySelector('video').pause()")
    page.wait_for_timeout(6000)
    before = get(live, "lessons")[0]
    page.wait_for_timeout(12000)
    after = get(live, "lessons")[0]
    assert (after["state"], after["updated"]) == ("watching", before["updated"])


CALL = b"""<!doctype html><title>Weekly 1:1</title><canvas id="c" width="960" height="540" hidden></canvas>
  <video id="v" width="960" height="540" muted autoplay></video><script>
  const c = document.getElementById("c").getContext("2d");
  setInterval(() => { c.fillStyle = `hsl(${(Date.now() / 20) % 360} 80% 50%)`; c.fillRect(0, 0, 960, 540); }, 100);
  document.getElementById("v").srcObject = document.getElementById("c").captureStream(10);
  </script>"""


def button_window(context, worker, page):
    """The window behind the toolbar button, as if it was opened on `page`."""
    page.bring_to_front()
    popup = context.new_page()
    popup.goto(f"chrome-extension://{worker.url.split('/')[2]}/popup.html")
    popup.add_init_script(
        "const all = chrome.tabs.query.bind(chrome.tabs);"
        f"chrome.tabs.query = async () => (await all({{}})).filter((t) => t.url === {page.url!r});"
    )
    popup.reload()
    return popup


def test_a_call_is_left_alone_until_somebody_asks(browser, live, site):
    port, pages = site
    pages["/call"] = ("text/html", CALL)
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://call.test:{port}/call")
    page.wait_for_function("document.querySelector('video').currentTime > 8")
    assert get(live, "lessons") == []
    popup = button_window(context, worker, page)
    popup.wait_for_selector("text=This looks like a live call")
    popup.click("text=Take notes anyway")
    [lesson] = wait_for(lambda: get(live, "lessons"), 20, "the class that somebody asked for")
    assert lesson["title"] == "Weekly 1:1"
    popup.wait_for_selector("#lesson:not([hidden])")


def test_a_site_can_be_left_out(browser, live, course):
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    popup = button_window(context, worker, page)
    popup.click("text=Never take notes on course.test")
    popup.wait_for_selector("text=You chose to take no notes on this site.")
    play(page, 1)
    page.wait_for_function("document.querySelector('video').currentTime > 7")
    assert get(live, "lessons") == []
    popup.click("text=Take notes on course.test again")
    wait_for(lambda: get(live, "lessons"), 20, "the lesson")
    popup.click("text=Never take notes on course.test")
    wait_for(lambda: get(live, "lessons")[0]["state"] != "watching", 20, "the end of the lesson that was playing")
    before = live[2].store.watched(1)
    at = page.evaluate("document.querySelector('video').currentTime")
    page.wait_for_function("(t) => document.querySelector('video').currentTime > t + 6", arg=at)
    assert live[2].store.watched(1) == before


def test_what_was_watched_during_a_pause_is_never_stored(browser, live, course):
    live[2].config.update({"paused": True})
    context, _ = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page, 4)
    page.wait_for_function("document.querySelector('video').currentTime > 45")
    live[2].config.update({"paused": False})
    wait_for(lambda: get(live, "lessons") and live[2].store.watched(1), 20, "the part after the pause")
    first = live[2].store.watched(1)[0][0]
    assert first > 25, "only what waited for the next message at most"
    wait_for(lambda: get(live, "lessons/1")["transcript"], 20, "the captions, for the rest of the lesson")
    assert min(f["t"] for f in wait_for(lambda: get(live, "lessons/1")["frames"], 20, "a screenshot")) > 25


def test_a_pause_holds_while_the_app_is_off(browser, live, course):
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")  # nothing listens there
    popup = button_window(context, worker, page)
    popup.click("text=Pause note-taking")
    popup.wait_for_selector("text=Note-taking is paused.")
    play(page, 4)
    page.wait_for_function("document.querySelector('video').currentTime > 45")
    assert popup.evaluate("chrome.runtime.sendMessage({ type: 'status' })")["kept"] == 0
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    wait_for(lambda: live[2].paused, 20, "the app to hear of the pause")
    page.evaluate("document.querySelector('video').pause()")
    popup.click("text=Resume note-taking")
    wait_for(lambda: not live[2].paused, 10, "the end of the pause")
    popup.wait_for_selector("text=Waiting while the video is paused")
    time.sleep(6)
    assert get(live, "lessons") == [], "nothing was watched outside of the pause"
    at = page.evaluate("document.querySelector('video').currentTime")
    play(page, 4)
    wait_for(lambda: get(live, "lessons") and live[2].store.watched(1), 20, "the part after the pause")
    assert live[2].store.watched(1)[0][0] >= at - 1


def test_an_open_lesson_page_shows_the_note_when_it_is_written(browser, live, course):
    context, _ = browser()
    dashboard = pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{course[0]}/learn/4")
    play(page)
    lesson = wait_for(lambda: get(live, "lessons"))[0]["id"]
    dashboard.goto(f"{live[0]}/#/lesson/{lesson}")
    dashboard.wait_for_selector("text=Watching.")
    dashboard.wait_for_selector("h2:has-text('Test yourself')", timeout=90000)


def test_a_browser_without_the_key_is_told_how_to_get_in(browser, live):
    context, _ = browser()
    page = context.new_page()
    page.goto(live[0])
    page.wait_for_selector("h1:has-text('Open your notes in this browser')")
    page.fill("#key-address", live[0])
    page.click("text=Open my notes")
    page.wait_for_selector("text=That is not the whole address")
    page.wait_for_timeout(4500)  # the page refreshes itself every four seconds, which must not empty the field
    assert page.input_value("#key-address") == live[0]
    page.fill("#key-address", f" {live[0]}/#token=wrong ")
    page.click("text=Open my notes")
    page.wait_for_selector("text=That key does not fit")
    page.fill("#key-address", f"{live[0]}/#token={live[1]}\n")
    page.click("text=Open my notes")
    page.wait_for_selector("#connect-extension")

    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_selector("#key-address")
    page.goto(f"{live[0]}/#token={live[1]}")  # the same tab, so only the part after # changes
    page.click("#connect-extension")
    page.wait_for_selector("text=Connected. Play a lesson to begin.")
    assert live[1] not in page.url


def test_settings_say_what_works(browser, live, tmp_path):
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/settings")
    page.wait_for_selector("h2:has-text('This browser is connected')")
    page.reload()
    page.wait_for_selector("h2:has-text('This browser is connected')")
    vault = tmp_path / "Vault"
    (vault / ".obsidian").mkdir(parents=True)
    (vault / "Study").mkdir()
    page.get_by_label("Notes app").select_option("obsidian")
    page.get_by_label("Obsidian vault").fill(str(vault / "Study"))
    page.click("text=Save and test this destination")
    page.wait_for_selector("text=That is a folder inside your vault")
    page.click("text=Use these settings")
    page.wait_for_selector("text=Saved. This works.")
    assert page.get_by_label("Obsidian vault").input_value() == str(vault)
    assert page.get_by_label("Name of each note").input_value() == "Study/{title}"


def test_live_notes_beside_the_video(browser, live, course):
    context, worker = browser()
    pair(context, live)
    video = context.new_page()
    video.goto(f"http://learn.test:{course[0]}/learn/4")
    play(video, 2)
    popup = context.new_page()
    popup.goto(f"chrome-extension://{worker.url.split('/')[2]}/popup.html")
    with context.expect_page() as opened:
        popup.evaluate("chrome.runtime.sendMessage({ type: 'live' })")
    beside = opened.value
    beside.wait_for_selector("h1:has-text('Deployments and Services')")
    assert "token" not in beside.url and not beside.locator("aside.brand, #search").first.is_visible()
    beside.wait_for_selector(".note h2", timeout=60000)
    first = beside.locator(".live-lines .star").first
    first.click()
    beside.wait_for_selector(".star[aria-pressed=true]")
    beside.fill("#live-note", "Ask about this")
    beside.click("text=Add")
    beside.wait_for_selector(".note >> text=Ask about this", timeout=30000)
    lesson = get(live, "lessons")[0]["id"]
    marks = get(live, f"lessons/{lesson}")["marks"]
    assert sorted(m["kind"] for m in marks) == ["important", "note"]
    assert all(m["t"] < 60 for m in marks), "at the moment of the video, not at its end"
    pages = len(context.pages)
    popup.evaluate("chrome.runtime.sendMessage({ type: 'live' })")
    assert len(context.pages) == pages, "a second press brings the same window back"
    play(video, 16)
    beside.wait_for_selector("text=Open the note", timeout=90000)
    with context.expect_page() as note:
        beside.click("text=Open the note")
    note.value.wait_for_selector(".note >> text=Your note:")


def test_questions_to_the_notes_and_tables(browser, live):
    store = live[2].store
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "Services", "course": "CKA"})
    term = {"term": "NodePort", "definition": {"text": "NodePort opens a port on every node.", "t": 7}}
    table = "|  | A |\n| --- | --- |\n| **Run** | `a \\| b` |"
    store.save_note(lesson, "rules", {"concepts": [term]}, f"# Services\n\n{table}\n\n1. First\n2. Second\n")
    store.set_state(lesson, "done")
    context, _ = browser()
    page = pair(context, live)
    page.click("aside >> text=Ask your notes")
    page.fill("main input", "What is a NodePort?")
    page.click("main >> text=Ask >> nth=-1")
    page.wait_for_selector(".answer >> text=opens a port on every node")
    page.click(".answer >> text=CKA: Services")
    page.wait_for_selector("main table")
    assert page.locator("td").all_inner_texts() == ["Run", "a | b"] and page.locator("ol li").count() == 2
    page.goto(f"{live[0]}/#/ask/penguins")
    page.wait_for_selector("text=do not seem to cover this")


def test_daily_review_and_exams(browser, live):
    store = live[2].store
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "CoreDNS", "course": "CKA"})
    asked = [
        {"question": "Why DNS?", "answer": "For names.", "t": 1},
        {"question": "What is a zone?", "answer": "A part."},
    ]
    store.save_note(lesson, "rules", {"questions": asked}, "# CoreDNS")
    store.set_state(lesson, "done")
    context, _ = browser()
    page = pair(context, live)
    page.reload()
    page.click("text=Daily review: 2 questions")
    page.click("text=Show the answer")
    page.click("text=Ask me again")
    for _ in range(2):
        page.click("text=Show the answer")
        page.click("text=I knew it")
    page.wait_for_selector("text=1 of 2 needed another try")
    wait_for(lambda: get(live, "status")["review"] == 0, what="the answers to be stored")
    steps = store.rows("SELECT step FROM reviews ORDER BY step")
    assert [r["step"] for r in steps] == [0, 1], "only the first try counts"
    page.click("text=More questions")
    page.wait_for_selector("text=Nothing to review today")

    page.click("aside >> text=Exams")
    page.locator("main select").select_option("cka")
    page.get_by_role("button", name="Add", exact=True).click()
    page.wait_for_selector("text=You have notes on 1 of 27 objectives, and ticked 0.")
    page.get_by_label("Understand and use CoreDNS").check()
    page.wait_for_selector("text=ticked 1.")
    page.check("#only-missing")
    assert page.locator(".objectives li").count() == 26


def test_screenshots_stay_small_until_somebody_clicks(browser, live):
    from PIL import Image

    store = live[2].store
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "Ports"})
    for name, size in (("wide", (1920, 1080)), ("tall", (900, 1800))):
        Image.new("RGB", size, "navy").save(store.lesson_dir(lesson) / f"{name}.jpg")
    wide, tall = (
        store.add_frame(lesson, n, f"{lesson}/{x}.jpg", "00", "scene") for n, x in enumerate(("wide", "tall"))
    )
    text = f"# Ports\n\n![Wide](frame:{wide})\n\nThe text.\n\n![Tall](frame:{tall})\n"
    store.save_note(lesson, "rules", {}, text)
    store.set_state(lesson, "done")
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/lesson/{lesson}")
    wait_for(lambda: page.locator(".note .shot img").count() == 2, what="the screenshots")
    for box in page.locator(".note .shot img").all():
        size = box.bounding_box()
        assert size["width"] <= 422 and size["height"] <= 242
    page.get_by_role("button", name="Enlarge: Wide").click()
    assert page.locator("dialog.zoom img").bounding_box()["width"] > 900
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog.zoom", state="detached")


def test_a_lab_and_scenarios(browser, live):
    base, token, pipeline = live
    store = pipeline.store
    lesson = store.open_lesson({"key": "l", "url": "https://learn.test/1", "title": "Pods", "course": "Kubernetes"})
    commands = [
        Code("kubectl apply -f pod.yaml", "bash", 20, output="pod/web created"),
        Code("kubectl get pods", "bash", 30, output="NAME  READY"),
        Code("sudo ufw deny 23/tcp", "bash", 40, output="Rule added"),
    ]
    note = Note("Pods", "rules", commands=commands, snippets=[Code("kind: Pod", "yaml", 10, name="pod.yaml")])
    store.save_note(lesson, "rules", note.to_dict(), "# Pods")
    page = browser()[0].new_page()
    page.goto(f"{base}/#token={token}")
    page.goto(f"{base}/#/lesson/{lesson}")
    page.get_by_role("button", name="Practise").click()
    page.get_by_text("0 of 4 steps done").wait_for()
    page.get_by_role("checkbox", name="1. Look at pod.yaml").check()
    page.get_by_role("checkbox", name="2. Run kubectl apply -f pod.yaml").check()
    page.get_by_text("2 of 4 steps done").wait_for()
    page.reload()
    page.get_by_text("2 of 4 steps done").wait_for()
    assert page.get_by_role("checkbox", name="2. Run").is_checked()
    assert page.get_by_text("kubectl delete -f pod.yaml").is_visible()
    with page.expect_download() as saved:
        page.get_by_role("button", name="Download the lab folder").click()
    names = zipfile.ZipFile(saved.value.path()).namelist()
    assert saved.value.suggested_filename == "Lab Pods.zip" and "Lab Pods/files/pod.yaml" in names

    page.get_by_role("link", name="Scenarios").click()
    page.get_by_text("Scenario 1 of").wait_for()
    asked = int(page.get_by_text("Scenario 1 of").inner_text().split()[-1])
    right = {(q["question"], q["code"]): q["options"][q["answer"]] for q in scenarios.build(*[store.notes()] * 2)}
    for n in range(asked):
        page.get_by_text(f"Scenario {n + 1} of").wait_for()
        shown = page.locator(".quiz pre")
        answer = right[page.locator(".quiz h2").inner_text(), shown.inner_text().strip() if shown.count() else ""]
        page.locator(".options label").filter(has_text=re.compile(f"^{re.escape(answer)}$")).click()
        page.get_by_text("Right.").wait_for()
        page.locator(".quiz .bar button").click()
    page.get_by_text(f"{asked} of {asked} right").wait_for()
    assert not page.get_by_role("link", name="progress").count()
    page.goto(f"{base}/#/lab/{lesson}")
    page.once("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Start again").click()
    page.get_by_text("0 of 4 steps done").wait_for()


def test_corrections_mock_exam_and_weak_spots(browser, live):
    store = live[2].store
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "CoreDNS and Ingress"})
    said = {
        "Pod": "A Pod is the smallest unit that you can deploy in Kubernetes.",
        "Ingress": "An Ingress is a set of rules for web traffic from outside.",
        "NodePort": "NodePort opens the same port on every node of the cluster.",
        "CoreDNS": "CoreDNS turns the names of things into addresses for everyone.",
        "Secret": "A Secret keeps passwords and tokens away from the image.",
    }
    concepts = [{"term": t, "definition": {"text": d, "t": 3}} for t, d in said.items()]
    asked = [{"question": f"What is {t}?", "answer": d, "t": 3} for t, d in said.items()]
    store.save_note(lesson, "ai:x", {"concepts": concepts, "questions": asked}, "# CoreDNS")
    store.add_cues(lesson, [Cue(0, 4, "Type cube control now.")])
    store.set_state(lesson, "done")
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/lesson/{lesson}")
    page.click("main >> text=Transcript")
    page.click("text=Fix a misheard word")
    page.get_by_label("It says").fill("cube control")
    page.get_by_label("It should say").fill("kubectl")
    page.click("text=Fix everywhere")
    page.wait_for_selector("text=Type kubectl now.")
    page.wait_for_selector("text=Found in 1 lesson. 1 note is being brought up to date.")
    page.click("text=Fix a misheard word")
    page.wait_for_selector("text=cube control → kubectl")

    page.click("aside >> text=Exams")
    page.locator("main select").select_option("cka")
    page.get_by_role("button", name="Add", exact=True).click()
    page.click("text=Mock exam")
    page.get_by_role("button", name="Start").click()
    page.wait_for_selector("text=Question 1 of 5.")
    for n in range(5):
        text = page.locator(".quiz h2").inner_text()
        right = next(t for t, d in said.items() if text.split("_____")[-1].strip(" .") in d)
        choice = right if n else next(x for x in page.locator(".options label").all_inner_texts() if x != right)
        if not n:
            missed = right
        page.get_by_label(choice, exact=True).check()
        page.click("text=Next" if n < 4 else "text=Finish")
    page.wait_for_selector("text=80% right")
    assert page.locator(".library section strong").inner_text() == missed
    wait_for(lambda: len(store.rows("SELECT 1 FROM reviews")) == 5, what="the answers to be stored")

    page.click("aside >> text=Weak spots")
    page.wait_for_selector(f"text=What is {missed}?")
    page.click("text=Practise these")
    page.click("text=Show the answer")
    page.click("text=I knew it")
    page.click("text=Back to your weak spots")
    page.wait_for_selector("text=Missed 1 time")


@pytest.mark.parametrize("running", [True, False])
def test_listening_to_a_video_without_captions(browser, live, course, running):
    port, pages = course
    pages["/silent"] = ("text/html", course_page("No captions here", captions=False))
    # A click on the toolbar button cannot be simulated, so this switch stands in for the permission it gives.
    _, worker = browser()
    extension_id = worker.url.split("/")[2]
    context, worker = browser(f"--allowlisted-extension-id={extension_id}")
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://course.test:{port}/silent")
    play(page, 1)
    wait_for(lambda: get(live, "lessons"))
    kept = []
    live[2].add_audio = lambda lesson, t, rate, data: kept.append((lesson, t, rate, data))
    if not running:
        worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")
    popup = context.new_page()
    popup.goto(f"chrome-extension://{extension_id}/popup.html")
    answer = popup.evaluate("""async () => {
      const [tab] = await chrome.tabs.query({ url: "*://course.test/*" });
      return chrome.runtime.sendMessage({ type: "listen", tabId: tab.id });
    }""")
    assert answer == {"ok": True}
    page.bring_to_front()
    if not running:
        time.sleep(32)  # long enough for a piece
        assert not kept
        worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    wait_for(lambda: kept, 50, "a piece of sound")
    lesson, t, rate, data = kept[0]
    assert (lesson, rate, data[:4]) == (1, 1.0, b"RIFF")
    assert 12 <= (len(data) - 44) / 32000 <= 29


def test_code_changes_open_and_a_screenshot_can_be_deleted(browser, live):
    from jotalong_core.models import Code, Note, Revision
    from jotalong_core.render import code_block
    from PIL import Image

    store = live[2].store
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "Deployments"})
    Image.new("RGB", (640, 360), "navy").save(store.lesson_dir(lesson) / "a.jpg")
    shot = store.add_frame(lesson, 5, f"{lesson}/a.jpg", "00", "scene")
    file = Code("replicas: 3\nname: web", "yaml", 5, name="web.yaml", history=[Revision(65, "replicas: 1\nname: web")])
    clean = Code("kubectl delete pod web", "bash", 9)
    text = f"# D\n\n{code_block(file, 'Screen:')}\n\n{code_block(clean, 'Screen:')}\n\n![Shot](frame:{shot})\n"
    store.save_note(lesson, "rules", Note("D", "rules", commands=[clean], snippets=[file]).to_dict(), text)
    store.set_state(lesson, "done")
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/lesson/{lesson}")
    assert not page.locator("text=+replicas: 3").is_visible()
    page.click("text=web.yaml changed at 01:05: 1 line added, 1 removed")
    page.wait_for_selector("text=+replicas: 3")
    assert page.locator("text=Careful, this deletes data or resources.").is_visible()
    page.wait_for_selector("text=An earlier version of JotAlong wrote this note.")
    page.click("main >> text=Screenshots (1)")
    page.on("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Delete the screenshot at").click()
    page.wait_for_selector("text=Screenshots (0)")
    page.goto(f"{live[0]}/#/library/commands")
    page.wait_for_selector("text=Careful, this deletes data or resources.")
    page.goto(f"{live[0]}/#/settings")
    page.get_by_label("How many screenshots").select_option("many")
    page.get_by_role("button", name="Save settings").click()
    page.wait_for_selector("text=Settings saved.")
    assert live[2].config["screenshot_changes"] == "many" and live[2].config["screenshot_gap"] == 0


def study_lesson(live, **info) -> int:
    """A lesson with everything that the page side by side shows."""
    from jotalong_core.models import Cue

    store = live[2].store
    lesson = store.open_lesson(
        {"key": "x:1", "url": "https://learn.test/1", "title": "Pods", "course": "Kubernetes", "teacher": "Ana", **info}
    )
    store.add_cues(lesson, [Cue(t, t + 4, f"Sentence at {t} seconds.") for t in range(0, 200, 5)])
    pod = {"term": "Pod", "definition": {"text": "A Pod is the smallest unit, around one container.", "t": 40}}
    base = {"term": "Container", "definition": {"text": "A container is a package for an application.", "t": 10}}
    code = [{"code": "kubectl get pods", "lang": "bash", "t": 60}]
    topics = [{"title": "First", "start": 0, "end": 60}, {"title": "Second", "start": 60, "end": 200}]
    data = {"concepts": [pod, base], "commands": code, "topics": topics}
    store.save_note(lesson, "rules", data, "# Pods\n\nA Pod is small. ([00:40](https://learn.test/1?t=40))")
    store.set_state(lesson, "done")
    return lesson


def test_notes_stand_beside_what_was_said_and_shown(browser, live):
    lesson = study_lesson(
        live, key="youtube:abcdefghijk", platform="youtube", url="https://www.youtube.com/watch?v=abcdefghijk"
    )
    context, _ = browser()
    page = pair(context, live)
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(f"{live[0]}/#/lesson/{lesson}")
    page.click("text=Side by side")
    page.wait_for_selector(".side .written")
    assert page.locator(".side .on").count() == 0
    page.click(".said .time >> nth=12")
    assert page.inner_text(".said .on").endswith("Sentence at 60 seconds.")
    assert "kubectl get pods" in page.inner_text(".code-panel .on")
    page.click(".written a:has-text('00:40')")
    assert page.inner_text(".said .on").endswith("Sentence at 40 seconds.")
    assert len(context.pages) == 2 or page.url.endswith(f"/side/{lesson}"), "a time in the note stays on this page"
    page.get_by_label("Go to a topic").select_option(label="01:00 Second")
    assert page.inner_text(".said .on").endswith("Sentence at 60 seconds.")
    assert page.locator("video, iframe").count() == 0
    page.click("text=Back to the lesson")
    page.wait_for_selector(".tabs")
    assert not page.locator("body.wide").count()
    for n in range(12):
        store = live[2].store
        picture = store.media / f"{n}.jpg"
        Image.new("RGB", (640, 360), "navy").save(picture)
        store.add_frame(lesson, n * 10, picture.name, "", "scene")
    page.goto(f"{live[0]}/#/side/{lesson}/110")
    page.wait_for_selector(".seen .on img")
    in_view = """() => { const a = document.querySelector(".seen .on").getBoundingClientRect(),
      b = document.querySelector(".seen .scroll").getBoundingClientRect(); return a.top >= b.top - 1 && a.bottom <= b.bottom + 1; }"""
    wait_for(lambda: page.evaluate(in_view), 10, "the screenshot of that moment in view")
    page.goto(f"{live[0]}/#/side/{lesson}/20")
    page.wait_for_selector(".said .on:has-text('at 20 seconds')")
    page.set_viewport_size({"width": 360, "height": 720})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "it fits on a phone"
    assert not [u for u in asked if live[0] not in u], "nothing is loaded from the site of the video"


def test_the_glossary_the_map_and_an_answer(browser, live):
    study_lesson(live)
    pod = {"term": "Pod", "definition": {"text": "A Pod is the largest unit, around one container.", "t": 5}}
    other = study_lesson(live, key="y:1", title="Pods again", course="Cloud", teacher="Tom")
    live[2].store.save_note(other, "rules", {"concepts": [pod]}, "# Pods again")
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/library/concepts")
    page.wait_for_selector(".compare")
    assert page.locator(".compare h3").all_inner_texts() == ["Ana", "Tom"]
    page.get_by_label("Which terms").select_option("several")
    assert page.locator(".library section").count() == 1
    page.click(".library .more")
    page.wait_for_selector("svg.map")
    assert page.locator("svg.map .here text").text_content() == "Pod"
    page.click("svg.map a:has-text('Container')")
    page.wait_for_selector("h1:has-text('Container')")
    page.get_by_label("Find a term").fill("pod")
    page.click(".found a")
    page.wait_for_selector(".path li >> nth=1")
    assert page.locator(".path li").first.inner_text().startswith("Container")
    page.keyboard.press("/")
    assert page.evaluate("document.activeElement.id") == "q"

    page.goto(f"{live[0]}/#/ask/What is a Pod%3F")
    page.wait_for_selector(".answer")
    said = page.inner_text(".answer")
    assert "Kubernetes: Pods at 00:40" in said and "Cloud: Pods again at 00:05" in said
    page.get_by_label("Where to look").select_option(label="Cloud")
    page.click("form.ask button")
    wait_for(lambda: page.evaluate("!document.querySelector('.answer')?.textContent.includes('Kubernetes: Pods')"), 10)
    assert "Cloud" in page.inner_text(".answer")


def test_the_dashboard_asks_before_a_course_is_sent(browser, live):
    lesson = study_lesson(live)
    context, _ = browser()
    page = pair(context, live)
    pipeline = live[2]
    pipeline.config.update({"provider_url": "https://ai.example.com", "allow_external": True, "engine": "ai"})
    page.goto(f"{live[0]}/#/lesson/{lesson}")
    page.wait_for_selector("h2:has-text('Send this course to ai.example.com?')")
    page.click("text=Keep it on this computer")
    page.wait_for_selector("text=This course stays on this computer")
    page.click("text=Whole course")
    page.wait_for_selector("text=Send it to ai.example.com")
    assert pipeline.store.consent(None, pipeline.store.course_of(lesson), "ai.example.com") is False


def test_a_document_renews_one_chapter_and_keeps_the_edits_in_another(browser, live):
    from types import SimpleNamespace

    from test_documents import write

    store = live[2].store
    app = SimpleNamespace(
        store=store, lesson=lambda **x: store.open_lesson({"url": "https://learn.test/1", "course": "Kubernetes", **x})
    )
    write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    write(app, 2, "Services", "A Service gives Pods one address.", term="Service")
    context, _ = browser()
    page = pair(context, live)
    page.reload()
    page.click("text=Documents")
    page.get_by_role("button", name="Write the handbook").click()
    page.wait_for_selector("h1:has-text('Kubernetes: handbook')")
    page.get_by_role("button", name=re.compile(r"^Edit: .*Pods")).click()
    page.fill("textarea", "My own words about **Pods**.")
    page.click("text=Save changes")
    page.wait_for_selector("strong:text-is('Pods')")

    write(app, 1, "Pods", "A Pod is the smallest unit.", term="Pod")
    write(app, 2, "Services", "A Service finds Pods by their labels.", term="Service")
    page.reload()
    page.wait_for_selector("text=Your notes have moved on")
    assert "can be renewed, changed by you" in page.inner_text(".contents")
    page.get_by_role("button", name=re.compile(r"^Renew: .*Services")).click()
    page.wait_for_selector(".chapter:has-text('by their labels')")
    assert "My own words about Pods." in page.inner_text("main")

    page.once("dialog", lambda d: d.dismiss())
    page.get_by_role("button", name=re.compile(r"^Write again from my notes: .*Pods")).click()
    assert "My own words about Pods." in page.inner_text("main")
    page.once("dialog", lambda d: d.accept())
    page.get_by_role("button", name=re.compile(r"^Write again from my notes: .*Pods")).click()
    page.wait_for_selector(".chapter:has-text('smallest unit')")
    page.get_by_role("button", name=re.compile(r"^Earlier versions \(\d\): .*Pods")).click()
    page.click("summary:has-text('with your changes')")
    page.locator("details[open] >> text=Go back to this version").click()
    page.wait_for_selector(".chapter .note:has-text('My own words about Pods.')")

    page.get_by_label("File format").select_option("html")
    with page.expect_download() as file:
        page.get_by_role("button", name="Download").click()
    text = Path(file.value.path()).read_text("utf-8")
    assert file.value.suggested_filename.endswith(".html") and "by their labels" in text

    page.set_viewport_size({"width": 360, "height": 720})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "it fits on a phone"
    page.once("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("button", name="Write the handbook").wait_for()


def test_the_settings_of_a_plugin_and_the_data_check(browser, live, monkeypatch):
    from jotalong_core.documents.formats import HtmlFormat
    from jotalong_core.plugins import Setting

    fields = [
        Setting("width", "Letters on each line", 80),
        Setting("key", "Door code", secret=True),
        Setting("on", "Colour", True),
    ]
    monkeypatch.setattr(HtmlFormat, "settings_fields", fields, raising=False)
    context, _ = browser()
    page = pair(context, live)
    page.goto(f"{live[0]}/#/settings")
    page.get_by_label("Letters on each line").fill("60")
    page.get_by_label("Door code", exact=True).fill("top-secret")
    page.get_by_label("Colour").uncheck()
    page.click("text=Save Web page (HTML)")
    page.wait_for_selector("text=Saved.")
    config = live[2].config
    assert config["plugin_settings"]["formats.html"] == {"width": 60, "on": False}
    assert config["plugin_secrets"]["formats.html"] == {"key": "top-secret"}
    page.reload()
    page.wait_for_selector("text=Letters on each line")
    assert page.get_by_label("Letters on each line").input_value() == "60"
    assert (
        "top-secret" not in page.content() and page.get_by_label("Door code", exact=True).input_value() != "top-secret"
    )
    page.click("text=Check my data")
    page.wait_for_selector("text=Everything is whole.")


def room_page(inside: str = "") -> bytes:
    """A room as such sites build it: tasks that open one at a time. All of its text is made up."""
    said = "A port is a numbered door on a machine, and each network service listens behind one of them."
    return f"""<!doctype html><title>TryHackMe | Finding Open Doors</title>
      <nav><a href="#">Dashboard</a> <a href="#">Task 1 Before you start</a></nav><h1>Finding Open Doors</h1>
      <style>body {{ font: 16px sans-serif }} .term {{ font-family: monospace; white-space: pre }}
        .shut {{ height: 0; overflow: hidden }}</style>
      <div id="tasks">
       <div class="task"><button aria-expanded="true" aria-controls="t1"><span>Task 1</span><span>Before you start</span></button>
        <div id="t1"><p>Enumeration means that you list the machines, ports and services of a network before you test
          anything. You should always have written permission before you scan a machine that is not yours.</p>
          <form><p>What is the secret word?</p><input type="text" value="my-secret-answer"><button>Submit</button></form></div></div>
       <div class="task"><button aria-expanded="false" aria-controls="t2"><span>Task 2</span><span>Scanning with Nmap</span></button>
        <div id="t2" class="shut"><h3>What a port is</h3><p>{said}</p>
          <ul><li><b>Open</b>: a program accepts connections on this port.</li>
              <li><b>Filtered</b>: a firewall drops the packets, so nothing answers.</li></ul>
          <p><strong>Asking for versions</strong></p>
          <p>Use the <code>-sV</code> option to ask each open port which version of a service it runs. Text such as
             &lt;script&gt; stays text.</p>
          <div class="term"><span>student@lab:~$ nmap -sV 10.0.0.5</span><br>22/tcp open  ssh<br>80/tcp open  http</div>
          <img src="/plan.png" width="640" height="300">{inside}
          <div class="q"><p>Which port does the web server use?</p><input value="my-secret-answer"></div></div></div>
       <div class="task"><button aria-expanded="false" aria-controls="t3"><span>Task 3</span><span>Never opened</span></button>
        <div id="t3" class="shut"><p>Nobody opened this task, so nothing of it may be in any note at all, however long
          this text is and however often the page is looked at.</p></div></div>
      </div>
      <script>for (const b of document.querySelectorAll("[aria-controls]")) b.onclick = () => {{
        for (const o of document.querySelectorAll("[aria-controls]"))
          document.getElementById(o.getAttribute("aria-controls")).className = o === b ? "" : "shut"; }};</script>""".encode()


READING = "--host-resolver-rules=MAP *.test 127.0.0.1, MAP *.tryhackme.com 127.0.0.1"


def test_a_room_becomes_one_note(browser, live, site, tmp_path):
    port, pages = site
    picture = Image.effect_noise((640, 300), 90)
    picture.save(tmp_path / "plan.png")
    pages["/plan.png"] = ("image/png", (tmp_path / "plan.png").read_bytes())
    pages["/room/opendoors"] = ("text/html", room_page())
    pages["/room/another"] = ("text/html", room_page().replace(b"Finding Open Doors", b"Another Room"))
    context, worker = browser(READING)
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://lab.tryhackme.com:{port}/room/opendoors")
    time.sleep(6)
    assert get(live, "lessons") == [], "nobody asked for notes yet"
    popup = button_window(context, worker, page)
    popup.click("text=Take notes of this room")
    popup.wait_for_selector("text=Taking notes of what you read")
    page.bring_to_front()
    wait_for(lambda: get(live, "lessons"), 20, "the first task")
    page.click("text=Scanning with Nmap")
    wait_for(lambda: get(live, "lessons/1")["frames"], 20, "the picture of the second task")
    popup.bring_to_front()
    popup.wait_for_selector("h1:has-text('Finding Open Doors')")
    popup.wait_for_selector("#course:has-text('Scanning with Nmap')")  # the task that is read now
    assert popup.evaluate(
        "[...document.querySelectorAll('main *')].every((x) => x.getBoundingClientRect().right <= 304)"
    ), "nothing sticks out"
    popup.fill("#text", "Try this at home")
    popup.click("#note button")
    popup.click("text=Write the note now")
    done = lambda: get(live, "lessons/1")["lesson"]["state"] == "done"  # noqa: E731
    wait_for(done, 60, "the note")
    [lesson] = get(live, "lessons")
    assert (lesson["title"], lesson["course"]) == ("Finding Open Doors", "TryHackMe")
    note = get(live, "lessons/1")["note"]["markdown"]
    assert note.startswith("# Finding Open Doors\n")
    heads = re.findall(r"^#{2,3} .+$", note, re.M)
    tasks = ["## Before you start", "## Scanning with Nmap", "### What a port is", "### Asking for versions"]
    assert [x for x in heads if x in tasks] == tasks, heads
    assert "A **port** is a numbered door" in note
    assert "**Filtered**: A firewall drops the packets" in note
    assert "```bash\nnmap -sV 10.0.0.5\n```" in note and "22/tcp open  ssh\n" in note
    assert "Try this at home" in note
    assert not re.search(r"\d\d:\d\d|video|captions|screen reader", note), note
    everything = json.dumps(get(live, "lessons/1"))
    for private in ("my-secret-answer", "secret word", "Nobody opened", "Dashboard"):
        assert private not in everything

    # Another day, one more task. It is added, and the others stay.
    page.reload()
    page.bring_to_front()
    page.click("text=Never opened")
    wait_for(lambda: "Nobody opened" in json.dumps(get(live, "lessons/1")["transcript"]), 20, "the third task")
    page.goto("about:blank")
    wait_for(lambda: done() and "## Never opened" in get(live, "lessons/1")["note"]["markdown"], 60, "the longer note")
    assert "## Before you start" in get(live, "lessons/1")["note"]["markdown"]
    assert len(get(live, "lessons")) == 1
    assert len(list(Path(live[2].config["notes_dir"]).rglob("*Finding Open Doors*.md"))) == 1

    page.goto(f"http://lab.tryhackme.com:{port}/room/another")
    page.bring_to_front()
    wait_for(lambda: any(x["title"] == "Another Room" for x in get(live, "lessons")), 20, "the next room, by itself")
    popup = button_window(context, worker, page)
    popup.click("text=Stop taking notes here")
    popup.wait_for_selector("text=Take notes of this room")


def test_an_article_is_read_only_when_somebody_asks(browser, live, site):
    port, pages = site
    text = "A deployment keeps the number of copies of a program that you asked for, and replaces one that stops. "
    article = f"""<!doctype html><title>How programs keep running | Example blog</title><header><a href="/">Home</a></header>
      <main><h1>How programs keep running</h1><p>{text * 2}</p><h2>Why copies matter</h2>
      <p>With three copies, one can stop without anybody noticing, because the other two answer.</p>
      <pre><code class="language-yaml">kind: Deployment\nspec:\n  replicas: 3</code></pre></main><footer>Imprint</footer>"""
    pages["/post"] = ("text/html", article.encode())
    pages["/other"] = ("text/html", article.replace("programs keep running", "others run").encode())
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://blog.test:{port}/post")
    popup = button_window(context, worker, page)
    popup.click("text=Take notes of this page")
    page.bring_to_front()
    wait_for(lambda: get(live, "lessons"), 20, "the article")
    page.goto(f"http://blog.test:{port}/other")
    wait_for(lambda: get(live, "lessons")[0]["state"] == "done", 60, "the note of the page that was left")
    time.sleep(5)
    [lesson] = get(live, "lessons")
    assert lesson["title"] == "How programs keep running"
    note = get(live, "lessons/1")["note"]["markdown"]
    assert "## Why copies matter" in note and "```yaml\nkind: Deployment\nspec:\n  replicas: 3\n```" in note
    assert "Imprint" not in note


def test_nothing_is_read_during_a_pause(browser, live, site):
    port, pages = site
    pages["/room"] = ("text/html", room_page())
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://tasks.test:{port}/room")
    popup = button_window(context, worker, page)
    popup.wait_for_selector("text=Take notes of this page")
    live[2].config.update({"paused": True})
    popup.wait_for_selector("text=Note-taking is paused.")
    assert not popup.is_visible("#read")
    page.bring_to_front()
    live[2].config.update({"paused": False})
    popup.click("text=Take notes of this page")
    page.bring_to_front()
    [lesson] = wait_for(lambda: get(live, "lessons"), 20, "a task on a site that has no file of its own")
    assert (lesson["title"], lesson["course"]) == ("Finding Open Doors", "")
    live[2].config.update({"paused": True})
    page.click("text=Scanning with Nmap")
    time.sleep(7)
    said = json.dumps(get(live, "lessons/1")["transcript"])
    assert "Enumeration" in said and "numbered door" not in said


WORDS = "Every service on a machine listens at a port, and a scanner asks each of them in turn. " * 2
SHAPES = {
    "headings and text side by side": f"""<main><h2>Task 1: First thing</h2><p>{WORDS}</p><h2>Task 2: Second thing</h2>
      <p>{WORDS}</p><pre>$ id</pre></main>""",
    "closed parts that are not there": f"""<div class="a"><div class="b"><div role="button"><div>Task 1</div>
      <div>First thing</div><div>3 questions</div></div></div><section>{WORDS}</section></div>
      <div class="a"><div class="b"><div role="button"><div>Task 2</div><div>Second thing</div></div></div></div>""",
    "details": f"""<details open><summary>Task 1 First thing</summary>{WORDS}</details>
      <details><summary>Task 2 Second thing</summary>{WORDS}</details>""",
    "a list of tasks beside them": f"""<aside class="card-header"><button>Task 1 First thing</button>
      <button>Task 2 Second thing</button></aside><div class="t"><h3 class="card-title"><span>Task 1</span>
      <span>First thing</span></h3><div><p>{WORDS}</p></div></div><div class="t"><h3 class="card-title"><span>Task 2</span>
      <span>Second thing</span></h3><div hidden>{WORDS}</div></div>""",
}


def test_tasks_are_found_however_the_page_is_built(browser):
    context, _ = browser()
    page = context.new_page()
    for name, body in SHAPES.items():
        page.set_content(f"<nav>Menu</nav>{body}<p>Task 9 is only named in this sentence.</p>")
        page.add_script_tag(path=EXTENSION / "content/page.js")
        found = page.evaluate(
            "JotAlong.page.tasks().map((t) => [t.number, t.title, JotAlong.page.read(t.body, t.header).blocks.map((b) => b.text)])"
        )
        assert [x[1] for x in found][:1] == ["First thing"], f"{name}: {found}"
        assert " ".join(found[0][2]).startswith("Every service on"), f"{name}: {found}"
        assert "Second thing" not in " ".join(found[0][2]), name
        assert all(x[0] in (1, 2) for x in found), name


def test_what_is_read_while_the_app_is_off_arrives_later(browser, live, site):
    port, pages = site
    pages["/room"] = ("text/html", room_page())
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://tasks.test:{port}/room")
    popup = button_window(context, worker, page)
    worker.evaluate("chrome.storage.local.set({ server: 'http://127.0.0.1:9' })")  # nothing listens there
    popup.click("text=Take notes of this page")
    page.bring_to_front()
    kept = "chrome.runtime.sendMessage({ type: 'status' }).then((x) => x.kept)"
    wait_for(lambda: popup.evaluate(kept), 20, "the first task to be kept")
    page.click("text=Scanning with Nmap")
    wait_for(lambda: popup.evaluate(kept) >= 3, 20, "the second task to be kept")
    assert get(live, "lessons") == []
    worker.evaluate("(server) => chrome.storage.local.set({ server })", live[0])
    both = lambda: get(live, "lessons") and get(live, "lessons/1")["transcript"]  # noqa: E731
    wait_for(lambda: "numbered door" in json.dumps(both()) and "Enumeration" in json.dumps(both()), 40, "both tasks")
    page.goto("about:blank")
    wait_for(lambda: get(live, "lessons/1")["lesson"]["state"] == "done", 40, "the note")
    note = get(live, "lessons/1")["note"]["markdown"]
    assert note.index("## Before you start") < note.index("## Scanning with Nmap")


def test_live_notes_stay_beside_the_page(browser, live, site):
    port, pages = site
    pages["/room"] = ("text/html", room_page())
    context, worker = browser()
    pair(context, live)
    page = context.new_page()
    page.goto(f"http://tasks.test:{port}/room")
    popup = button_window(context, worker, page)
    popup.click("text=Take notes of this page")
    page.bring_to_front()
    wait_for(lambda: get(live, "lessons"), 20, "the first task")
    popup.bring_to_front()
    popup.click("text=Live notes beside the page")
    panels = "chrome.runtime.getContexts({ contextTypes: ['SIDE_PANEL'] }).then((x) => x.length)"
    wait_for(lambda: worker.evaluate(panels) == 1, 10, "the side panel")
    page.bring_to_front()
    page.click("h1")
    page.click("text=Scanning with Nmap")
    time.sleep(1)
    assert worker.evaluate(panels) == 1, "a click on the page leaves it open"
    # The panel itself cannot be looked into from here, so its page is opened in a tab.
    panel = context.new_page()
    panel.goto(f"chrome-extension://{worker.url.split('/')[2]}/panel.html")
    notes = panel.frame_locator("iframe")
    notes.locator("h1:has-text('Finding Open Doors')").wait_for(timeout=15000)
    notes.locator(".note h3:has-text('Before you start')").wait_for(timeout=20000)
    # A website cannot show the notes inside itself.
    pages["/evil"] = ("text/html", f"<iframe src='{live[0]}/?live'></iframe>".encode())
    evil = context.new_page()
    evil.goto(f"http://evil.test:{port}/evil")
    time.sleep(1)
    assert not any(f.url.startswith(live[0]) for f in evil.frames)
