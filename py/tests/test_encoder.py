"""encode_clippy_json: the _clippy_json serialization hook."""

import json

import pytest

import clippy
from clippy.backends.fs.execution import encode_clippy_json

# See test_instances.py: G is the fake class built from py/tests/backend/G/.
# G.echo returns its argument exactly as the backend received it.
G = clippy.G


class Hooked:
    """Serializes itself as a dict that may contain other encodable objects."""

    def __init__(self, payload):
        self.payload = payload

    def _clippy_json(self):
        return {"hooked": self.payload}


class CatchAll:
    """Answers every attribute lookup, but defines no _clippy_json."""

    def __getattr__(self, name):
        return lambda: {"should": "not be used"}


def dumps(o):
    return json.loads(json.dumps(o, default=encode_clippy_json))


@pytest.fixture
def a(tmp_path):
    return G(str(tmp_path / "a"))


def test_hook_output_is_used():
    assert dumps(Hooked([1, "x"])) == {"hooked": [1, "x"]}


def test_hook_output_is_encoded_recursively(a):
    a.add_series("pagerank")
    out = dumps(Hooked({"pred": a.node.pagerank > 3, "inner": Hooked(None)}))
    pred = out["hooked"]["pred"]
    assert pred["expression_type"] == "jsonlogic"
    assert {"var": "node.pagerank"} in pred["rule"][">"]
    assert out["hooked"]["inner"] == {"hooked": None}


def test_catch_all_getattr_does_not_trigger_hook():
    # Not serializable, exactly as before the hook existed.
    with pytest.raises(ValueError):
        json.dumps(CatchAll(), default=encode_clippy_json)


def test_instance_attribute_does_not_trigger_hook():
    o = Hooked(1)
    o.__dict__["_clippy_json"] = lambda: "instance"
    assert dumps(o) == {"hooked": 1}

    class Plain:
        pass

    p = Plain()
    p._clippy_json = lambda: "instance"
    with pytest.raises(ValueError):
        json.dumps(p, default=encode_clippy_json)


def test_hooked_object_as_method_argument(a):
    a.add_series("pagerank")
    ret = a.echo(Hooked({"pred": a.node.pagerank > 3}))
    assert ret["hooked"]["pred"]["expression_type"] == "jsonlogic"
