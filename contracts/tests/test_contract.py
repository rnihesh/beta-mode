import pytest
from beta_contracts import StartCommand, WarningEvent, client_command_adapter, server_event_adapter
from beta_contracts.export import PATH, render
from pydantic import ValidationError


def test_schema_file_is_current():
    assert PATH.read_text() == render(), "run `make contracts`"


def test_client_commands_are_told_apart_by_type():
    assert isinstance(client_command_adapter.validate_json('{"type":"start"}'), StartCommand)
    with pytest.raises(ValidationError):
        client_command_adapter.validate_json('{"type":"hang_up"}')


def test_warning_event_round_trips():
    raw = {
        "type": "warning",
        "warning": {
            "kind": "digital_arrest",
            "lang": "hi",
            "text": "फ़ोन काट दीजिए",
            "text_en": "Hang up",
        },
        "verdict": {"risk": 90, "level": "danger"},
    }
    assert isinstance(server_event_adapter.validate_python(raw), WarningEvent)
