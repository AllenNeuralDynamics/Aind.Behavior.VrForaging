from pathlib import Path

from sprig import load_spec

SPEC_PATH = Path(__file__).parents[4] / "protocol.yml"


def test_protocol_matches_spec():
    spec = load_spec(SPEC_PATH)

    assert set(spec.operations) == {"Start", "Stop"}
    assert set(spec.operations["Start"].errors) == {"AlreadyRunning", "StartTimedOut"}
    assert set(spec.operations["Stop"].errors) == {"NotRunning"}
    assert spec.endpoints.zmq.rpc == 5600
    assert spec.endpoints.zmq.events == 5601
    assert spec.endpoints.http.port == 5602


def test_generated_module_imports():
    from aind_behavior_vr_foraging.protocol import VrForagingProtocol

    assert hasattr(VrForagingProtocol, "start")
    assert hasattr(VrForagingProtocol, "stop")
