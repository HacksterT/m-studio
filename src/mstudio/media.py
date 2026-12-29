"""The client for media-services, and the only place this repo can spend money.

Every paid method goes through `_pay`: estimate from the service's own prices, check and record
against the budget, send once, settle. A paid request is never sent twice.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from mstudio.problem import StudioError
from mstudio.series import Plan
from mstudio.spend import Budget

URL = "http://127.0.0.1:8410"
VIDEO_MODEL = "video-1.5"
VIDEO_RESOLUTION = "720p"  # the most it gives with reference pictures
IMAGE_MODEL = "image-2.0"
IMAGE_RESOLUTION = "2k"
IMAGE_QUALITY = "medium"

FREE_TIMEOUT = httpx.Timeout(120, connect=5)  # a status call may wait for a finished clip
PAID_TIMEOUT = httpx.Timeout(900, connect=5)  # pictures and narration answer when finished

# How a clip can end, and what each means for the bill. `stale` is not here: the service gave up
# waiting for it, so it keeps counting at its estimate.
ENDED = {"done", "rejected", "expired", "failed"}


class MediaError(StudioError):
    """media-services refused or failed a request, in its own words."""

    def __init__(self, detail: str, status: int | None = None):
        self.detail = detail
        self.status = status
        super().__init__(detail)


class MediaOff(MediaError):
    """media-services is not running. Nothing was sent."""


class LostAnswer(MediaError):
    """A paid request went out and no usable answer came back. It may have been charged."""


@dataclass(frozen=True)
class Prices:
    """What the service charges now. Read from it every time, never written here."""

    image_models: dict
    video_models: dict
    usd_per_million_chars: float

    def clip(
        self,
        seconds: float,
        pictures: int = 0,
        model: str = VIDEO_MODEL,
        resolution: str = VIDEO_RESOLUTION,
    ) -> float:
        return seconds * self._second(model, resolution) + self.clip_pictures(pictures, model)

    def clip_pictures(self, pictures: int, model: str = VIDEO_MODEL) -> float:
        return pictures * _price(self.video_models, model, "image_input_usd")

    def images(
        self,
        n: int,
        references: int = 0,
        model: str = IMAGE_MODEL,
        resolution: str = IMAGE_RESOLUTION,
        quality: str = IMAGE_QUALITY,
    ) -> float:
        # The service may charge references once a request and not once a picture. No run here
        # has shown which, so this takes the higher, and settling records the real cost.
        each = _price(self.image_models, model, "rates_per_image", quality, resolution)
        return n * (each + references * _price(self.image_models, model, "image_input_usd"))

    def narration(self, text: str) -> float:
        return len(text) * self.usd_per_million_chars / 1_000_000

    def _second(self, model: str, resolution: str) -> float:
        return _price(self.video_models, model, "rates_per_second", resolution)


@dataclass(frozen=True)
class Estimate:
    """What a whole episode costs if every planned take is rendered once."""

    clips: float
    pictures: float
    voiceover: float

    @property
    def total(self) -> float:
        return self.clips + self.pictures + self.voiceover


def estimate_plan(plan: Plan, prices: Prices) -> Estimate:
    return Estimate(
        clips=sum(p.takes * prices.clip(p.shot.seconds) for p in plan.shots),
        pictures=sum(p.takes * prices.clip_pictures(len(p.pictures)) for p in plan.shots),
        voiceover=sum(prices.narration(v.text) for v in plan.episode.voiceover),
    )


@dataclass
class Media:
    url: str = field(default_factory=lambda: os.environ.get("MSTUDIO_MEDIA_URL") or URL)
    transport: httpx.BaseTransport | None = None  # tests put a fake service here

    def __post_init__(self) -> None:
        # trust_env off, so a proxy setting cannot send a local request elsewhere.
        self._http = httpx.Client(base_url=self.url, transport=self.transport, trust_env=False)
        self._prices: Prices | None = None

    # Free

    def unreachable(self) -> str | None:
        """Why the service cannot be used just now, or None if it answers."""
        try:
            self._send("GET", "/api/narrate/options", httpx.Timeout(3))
        except MediaError as e:
            return e.detail
        return None

    def prices(self) -> Prices:
        """Current prices, asked for once by each command."""
        if self._prices is None:
            images = self._free("GET", "/api/imagine/models")
            videos = self._free("GET", "/api/imagine/video/models")
            narration = self._free("GET", "/api/narrate/options")
            try:
                self._prices = Prices(
                    image_models={m["key"]: m for m in images["models"]},
                    video_models={m["key"]: m for m in videos["models"]},
                    usd_per_million_chars=float(narration["usd_per_million_chars"]),
                )
            except (KeyError, TypeError, ValueError):
                raise MediaError("media-services gave prices this repo cannot read") from None
        return self._prices

    def voices(self) -> list[dict]:
        """Every voice there is. Clips take only those that are not custom."""
        found = self._free("GET", "/api/narrate/voices").get("voices")
        if not isinstance(found, list) or not all(v.get("voice_id") for v in found):
            raise MediaError("media-services gave voices this repo cannot read")
        return found

    def upload_picture(self, path: Path) -> str:
        """Send a picture to build other pictures from. Returns its file_id."""
        return self._upload("/api/imagine/upload", path)

    def upload_clip_picture(self, path: Path) -> str:
        """Send a picture to attach to clips. Returns its file_id."""
        return self._upload("/api/imagine/video/upload", path)

    def clip_status(self, budget: Budget, request_id: str) -> dict:
        """Where a clip is. The first answer that it has ended also settles its cost."""
        entry = budget.for_request(request_id)
        answer = self._free("GET", f"/api/imagine/video/status/{request_id}")
        status = answer.get("status")
        if status in ENDED:
            cost = 0.0 if status == "failed" else answer.get("cost_usd")
            budget.settle(entry.id, status, cost)
        return answer

    def download(self, url: str) -> bytes:
        """A finished file, by the url the service gave for it."""
        if not url.startswith("/"):
            raise MediaError(f"{url} is not a file of media-services")
        return self._exchange("GET", url, FREE_TIMEOUT).content

    # Paid

    def generate_images(
        self,
        budget: Budget,
        what: str,
        prompt: str,
        n: int,
        references: list[str] | None = None,
    ) -> dict:
        """Make n pictures, 9:16, from a prompt and the file_ids it cites. Waits for them."""
        references = references or []
        entry, answer = self._pay(
            budget,
            what,
            self.prices().images(n, len(references)),
            "/api/imagine/generate",
            {
                "prompt": prompt,
                "model": IMAGE_MODEL,
                "aspect_ratio": "9:16",
                "resolution": IMAGE_RESOLUTION,
                "quality": IMAGE_QUALITY,
                "n": n,
                "references": [{"file_id": f} for f in references],
            },
            needs="images",
        )
        budget.settle(entry, "done", answer.get("cost_usd"))
        return answer

    def submit_clip(
        self,
        budget: Budget,
        what: str,
        prompt: str,
        seconds: int,
        pictures: list[str] | None = None,
        voices: list[str] | None = None,
        resolution: str = VIDEO_RESOLUTION,
        first_frame: str | None = None,
    ) -> dict:
        """Start a clip. The answer has a request_id for clip_status, which settles the cost.

        A first frame is <IMAGE_0> in the prompt, and the pictures follow it.
        """
        pictures = pictures or []
        opening = {"image_file_id": first_frame} if first_frame else {}
        entry, answer = self._pay(
            budget,
            what,
            self.prices().clip(seconds, len(pictures) + len(opening), resolution=resolution),
            "/api/imagine/video/generate",
            {
                "prompt": prompt,
                "model": VIDEO_MODEL,
                "duration": seconds,
                "resolution": resolution,
                "aspect_ratio": "9:16",
                "reference_images": [{"file_id": f} for f in pictures],
                "voices": voices or [],
                **opening,
            },
            needs="request_id",
        )
        budget.accept(entry, answer["request_id"])
        return answer

    def synthesize(self, budget: Budget, what: str, text: str, voice_id: str) -> dict:
        """Speak a line. Waits for it."""
        entry, answer = self._pay(
            budget,
            what,
            self.prices().narration(text),
            "/api/narrate/synthesize",
            {"text": text, "voice_id": voice_id},
            needs="url",
        )
        budget.settle(entry, "done", answer.get("cost_usd"))
        return answer

    def _pay(
        self, budget: Budget, what: str, estimate: float, path: str, body: dict, needs: str
    ) -> tuple[str, dict]:
        """The one door. Refuse or record, send once, and say what is known if it goes wrong.

        Returns the entry to settle, and an answer that holds `needs`.
        """
        entry = budget.reserve(what, estimate)
        try:
            answer = self._send("POST", path, PAID_TIMEOUT, json=body)
        except MediaOff:
            budget.settle(entry, "not sent", 0.0)
            raise
        except LostAnswer as e:
            raise LostAnswer(f"{what}: {e.detail}. {_KEPT}") from None
        except MediaError as e:
            if e.status is not None and 400 <= e.status < 500:  # refused before any render
                budget.settle(entry, "refused", 0.0)
                raise
            raise MediaError(f"{what}: {e.detail}. {_KEPT}", e.status) from None
        if not answer.get(needs):
            raise LostAnswer(f"{what}: media-services answered without {needs}. {_KEPT}")
        return entry, answer

    def _free(self, method: str, path: str, **kwargs) -> dict:
        return self._send(method, path, FREE_TIMEOUT, **kwargs)

    def _upload(self, path: str, file: Path) -> str:
        data = file.read_bytes()
        kind = "image/" + picture_suffix(data).replace(".jpg", ".jpeg").removeprefix(".")
        answer = self._free("POST", path, files={"file": (file.name, data, kind)})
        if not answer.get("file_id"):
            raise MediaError(f"media-services took {file.name} and gave no file_id")
        return answer["file_id"]

    def _send(self, method: str, path: str, timeout: httpx.Timeout, **kwargs) -> dict:
        answer = _json(self._exchange(method, path, timeout, **kwargs))
        if not isinstance(answer, dict):
            raise LostAnswer("media-services gave an answer this repo cannot read")
        return answer

    def _exchange(self, method: str, path: str, timeout: httpx.Timeout, **kwargs) -> httpx.Response:
        try:
            response = self._http.request(method, path, timeout=timeout, **kwargs)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise MediaOff(
                f"media-services is not running at {self.url}. Start it from its own repo with"
                " ./scripts/media-services-start.sh"
            ) from None
        except httpx.TransportError as e:
            raise LostAnswer(f"no answer from media-services ({type(e).__name__})") from None
        if not response.is_success:
            raise MediaError(_detail(_json(response), response.status_code), response.status_code)
        return response


_KEPT = "It may have been charged, so it still counts at its estimate, and is not sent again"


def picture_suffix(data: bytes) -> str:
    """A picture's extension by its contents, whatever its name says."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    raise MediaError("a file that should be a picture is not a PNG, JPEG or WebP")


def _json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _detail(answer: object, status: int) -> str:
    detail = answer.get("detail") if isinstance(answer, dict) else None
    if isinstance(detail, list):  # a field the service's own form check refused
        parts = [d for d in detail if isinstance(d, dict)]
        detail = "; ".join(
            f"{'.'.join(str(x) for x in d.get('loc', ()))}: {d.get('msg', '')}" for d in parts
        )
    return str(detail) if detail else f"media-services answered {status}"


def _price(models: dict, model: str, *keys: str) -> float:
    value = models.get(model)
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise MediaError(f"media-services gives no price for {model} ({', '.join(keys)})")
    return float(value)
