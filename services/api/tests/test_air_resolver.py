import asyncio
import json
from pathlib import Path

from app.air.providers.base import ProviderPayload
from app.air.providers.cpcb import CPCBProvider
from app.air.providers.open_meteo import OpenMeteoProvider
from app.air.resolver import AirDataResolver

FIXTURES = Path(__file__).parent / "fixtures"


class FailingProvider:
    name = "failing-source"

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        raise RuntimeError("Upstream 503")


class FixtureOpenMeteoProvider:
    name = "open-meteo"

    async def fetch(self, lat: float, lng: float) -> ProviderPayload:
        data = json.loads((FIXTURES / "open_meteo_delhi.json").read_text(encoding="utf-8"))
        return OpenMeteoProvider.parse_response(data)


def test_cpcb_fixture_sanitization():
    data = json.loads((FIXTURES / "cpcb_delhi.json").read_text(encoding="utf-8"))
    payload = CPCBProvider.parse_nearest_station(data, 28.6315, 77.2167)
    assert "Mandir Marg" in payload.source
    assert payload.pm25 == 210.0


def test_fallback_and_single_upstream_call_per_cell():
    resolver = AirDataResolver(providers=[FailingProvider(), FixtureOpenMeteoProvider()])

    async def _run():
        r1 = await resolver.get_air(28.6315, 77.2167)
        r2 = await resolver.get_air(28.6316, 77.2168)  # Same H3 cell
        assert r1.source == "open-meteo"
        assert r1.aqi > 300
        assert r1.cached is False
        assert r2.cached is True
        assert resolver.upstream_call_counts["open-meteo"] == 1

    asyncio.run(_run())
