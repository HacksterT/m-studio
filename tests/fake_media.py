"""A media-services that charges nothing. Give a test `fake.media()` in place of the real client.

It answers in the real one's shapes and remembers what it was sent. Later stories use it too.
"""

import json

import httpx

from mstudio.media import Media

PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff\xe0"

PAID = (
    "/api/imagine/generate",
    "/api/imagine/video/generate",
    "/api/narrate/synthesize",
)


class FakeMedia:
    def __init__(self) -> None:
        self.off = False
        self.requests: list[tuple[str, str]] = []
        self.paid: list[tuple[str, dict]] = []  # path and body of each request that costs money
        self.clips: dict[str, dict] = {}  # request_id to its status answer. Tests change these
        self.fail: Exception | httpx.Response | None = None  # what the next paid request meets
        self.picture = PNG  # what every finished picture's file holds
        self.gone: set[str] = set()  # urls whose files have been deleted
        self.during = None  # called while a paid request is being answered
        self.endings: list[tuple[str, dict]] = []  # how the next clips end. After these, done
        self.in_flight: list[int] = []  # how many clips were rendering each time some ended

    def media(self) -> Media:
        return Media(url="http://fake", transport=httpx.MockTransport(self._answer))

    def finish(self, request_id: str, status: str, **fields) -> None:
        self.clips[request_id] = {"request_id": request_id, "status": status, **fields}

    def finish_all(self, *_) -> None:
        """Every clip in flight ends. Stands in for the wait between two looks."""
        waiting = [i for i, clip in self.clips.items() if clip["status"] == "pending"]
        self.in_flight.append(len(waiting))
        for i in waiting:
            status, fields = self.endings.pop(0) if self.endings else ("done", {})
            if status == "done":
                run = f"run-{i}"
                fields = {"url": f"/media/videos/{run}/video.mp4", "run_id": run} | fields
                fields = {"cost_usd": 0.5} | fields
            self.finish(i, status, **fields)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if self.off:
            raise httpx.ConnectError("refused", request=request)
        path = request.url.path
        self.requests.append((request.method, path))
        if path in PAID:
            body = json.loads(request.content)
            self.paid.append((path, body))
            if self.during:
                self.during()
            if self.fail:
                failure, self.fail = self.fail, None
                if isinstance(failure, Exception):
                    raise failure
                return failure
            return httpx.Response(200, json=self._made(path, body))
        if path.startswith("/api/imagine/video/status/"):
            return httpx.Response(200, json=self.clips[path.rsplit("/", 1)[1]])
        if path.startswith("/media/"):
            if path in self.gone:
                return httpx.Response(404, json={"detail": "Not Found"})
            return httpx.Response(200, content=self.picture + path.encode())
        return httpx.Response(200, json=self._free(path))

    def _made(self, path: str, body: dict) -> dict:
        n = len(self.paid)
        if path == "/api/imagine/generate":
            images = [{"url": f"/media/images/run-{n}/{i}.png"} for i in range(body["n"])]
            cost = body["n"] * 0.08 + len(body["references"]) * 0.01
            return {"run_id": f"run-{n}", "images": images, "cost_usd": cost}
        if path == "/api/narrate/synthesize":
            return {"run_id": f"run-{n}", "url": f"/media/audio/run-{n}.mp3", "cost_usd": 0.0004}
        self.finish(f"clip-{n}", "pending", progress=0)
        return {"request_id": f"clip-{n}", "status": "pending"}  # no run_id until it ends

    def _free(self, path: str) -> dict:
        if path.endswith("/upload"):
            return {"file_id": f"file-{len(self.requests)}"}
        return {
            "/api/imagine/models": {
                "default": "image-2.0",
                "models": [
                    {
                        "key": "image-2.0",
                        "rates_per_image": {"medium": {"1k": 0.06, "2k": 0.08}},
                        "image_input_usd": 0.01,
                    }
                ],
            },
            "/api/imagine/video/models": {
                "default": "video-1.5",
                "models": [
                    {
                        "key": "video-1.5",
                        "rates_per_second": {"480p": 0.08, "720p": 0.14, "1080p": 0.25},
                        "image_input_usd": 0.01,
                        "max_reference_images": 14,
                        "max_voices": 3,
                        "reference_max_resolution": "720p",
                        "reference_max_seconds": 15,
                    }
                ],
            },
            "/api/narrate/voices": {
                "voices": [
                    {"voice_id": "own1", "name": "Mine", "gender": "male", "custom": True},
                    {"voice_id": "iris", "name": "Iris", "gender": "female", "custom": False},
                    {"voice_id": "leo", "name": "Leo", "gender": "male", "custom": False},
                    {"voice_id": "rex", "name": "Rex", "gender": "male", "custom": False},
                ]
            },
            "/api/narrate/options": {"usd_per_million_chars": 15.0},
        }[path]
