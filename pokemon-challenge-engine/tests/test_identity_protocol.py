"""Additive v2 individual identities; legacy producer messages stay usable."""
import json
import struct

import pytest

from app.bridge.protocol import ProtocolError, SCRIPT_VERSION, parse_message
from app.core.pokemon_identity import pokemon_identity
from test_bridge_protocol import party_message


def identity_message(**changes):
    data = party_message(protocol_version=2, script_version=SCRIPT_VERSION, observation=None)
    data["capabilities"].append("party_identity")
    data["party"][0].update(personality_id=0xEE123456, original_trainer_id=0xABCDEF00)
    return data | changes


def decode(data):
    return parse_message(json.dumps(data).encode())


@pytest.mark.parametrize("version,script", [(1, "0.2.0"), (2, "0.3.0"), (2, "0.4.0"), (2, "0.5.0")])
def test_legacy_party_fields_are_unchanged(version, script):
    data = party_message(protocol_version=version, script_version=script)
    if version == 2:
        data["observation"] = None
    assert decode(data).party == data["party"]
    assert pokemon_identity(decode(data).party[0]) is None


def test_new_identity_roundtrips_without_a_protocol_bump():
    data = identity_message()
    result = decode(data)
    assert result.protocol_version == 2 and result.script_version == SCRIPT_VERSION
    assert result.party == data["party"]
    assert pokemon_identity(result.party[0]) == "gen5:ee123456:abcdef00"




@pytest.mark.parametrize("field", ["personality_id", "original_trainer_id"])
@pytest.mark.parametrize("value", [-1, 0x100000000, True, False, 1.0, "12", {}, []])
def test_identity_accepts_only_exact_unsigned_32_bit_integers(field, value):
    data = identity_message()
    data["party"][0][field] = value
    with pytest.raises(ProtocolError):
        decode(data)


@pytest.mark.parametrize("value", [0, 0xFFFFFFFF, None])
def test_identity_unsigned_boundaries_and_unknown(value):
    data = identity_message()
    data["party"][0].update(personality_id=value, original_trainer_id=value)
    assert decode(data).party[0]["personality_id"] == value


def test_identity_requires_its_capability():
    data = identity_message()
    data["capabilities"].remove("party_identity")
    with pytest.raises(ProtocolError, match="capacité"):
        decode(data)


@pytest.mark.parametrize("version,script", [(1, "0.2.0"), (2, "0.3.0")])
def test_older_scripts_cannot_claim_the_new_identity(version, script):
    data = identity_message(protocol_version=version, script_version=script)
    if version == 1:
        del data["observation"]
    with pytest.raises(ProtocolError):
        decode(data)


def test_incomplete_pair_can_be_transported_but_is_not_strong_identity():
    data = identity_message()
    del data["party"][0]["original_trainer_id"]
    assert pokemon_identity(decode(data).party[0]) is None


def test_duplicate_individuals_remain_visible_for_run_ambiguity_handling():
    data = identity_message(party_size=2)
    data["party"].append(data["party"][0] | {"slot": 2})
    party = decode(data).party
    assert len(party) == 2
    assert pokemon_identity(party[0]) == pokemon_identity(party[1])


@pytest.mark.parametrize("script", [[], {}, None, 4, "0.6.0"])
def test_unknown_or_malformed_script_version_is_protocol_error(script):
    with pytest.raises(ProtocolError):
        decode(identity_message(script_version=script))
