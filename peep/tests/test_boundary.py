from __future__ import annotations

import inspect
from dataclasses import FrozenInstanceError

import peep
from peep.boundary import (
    COMMAND_END_PREFIX,
    COMMAND_START_PREFIX,
    CommandEndBoundary,
    CommandStartBoundary,
    decode_command_end,
    decode_command_start,
    encode_command_end,
    encode_command_end_prefix,
    encode_command_start,
)


def test_start_prefix_exact_value() -> None:
    assert COMMAND_START_PREFIX == "__PEEP_COMMAND_START__:"


def test_end_prefix_exact_value() -> None:
    assert COMMAND_END_PREFIX == "__PEEP_COMMAND_END__:"


def test_start_boundary_frozen() -> None:
    boundary = CommandStartBoundary(command_id="cmd-1")
    try:
        boundary.command_id = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_end_boundary_frozen() -> None:
    boundary = CommandEndBoundary(command_id="cmd-1", exit_code=0)
    try:
        boundary.command_id = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_simple_start_round_trip() -> None:
    line = encode_command_start("cmd-1")
    boundary = decode_command_start(line)
    assert boundary == CommandStartBoundary(command_id="cmd-1")


def test_simple_end_round_trip() -> None:
    line = encode_command_end("cmd-1", 0)
    boundary = decode_command_end(line)
    assert boundary == CommandEndBoundary(command_id="cmd-1", exit_code=0)


def test_spaces_round_trip() -> None:
    command_id = "cmd with spaces"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]
    assert decode_command_end(encode_command_end(command_id, 0)).command_id == command_id  # type: ignore[union-attr]


def test_colons_round_trip() -> None:
    command_id = "cmd:with:colons"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]
    assert decode_command_end(encode_command_end(command_id, 0)).command_id == command_id  # type: ignore[union-attr]


def test_unicode_round_trip() -> None:
    command_id = "cmd-\u00e9\u4e2d"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]
    assert decode_command_end(encode_command_end(command_id, 0)).command_id == command_id  # type: ignore[union-attr]


def test_newline_round_trip() -> None:
    command_id = "cmd\nline"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]
    assert decode_command_end(encode_command_end(command_id, 0)).command_id == command_id  # type: ignore[union-attr]


def test_start_marker_text_round_trip() -> None:
    command_id = "__PEEP_COMMAND_START__:x"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]


def test_end_marker_text_round_trip() -> None:
    command_id = "__PEEP_COMMAND_END__:x"
    assert decode_command_start(encode_command_start(command_id)).command_id == command_id  # type: ignore[union-attr]


def test_marker_does_not_contain_raw_id_with_delimiters() -> None:
    command_id = "a:b\nc:"
    encoded = encode_command_start(command_id)
    assert command_id not in encoded


def test_empty_command_id_rejected_by_start_encoding() -> None:
    try:
        encode_command_start("")
    except ValueError as exc:
        assert str(exc) == "command_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_command_id_rejected_by_end_encoding() -> None:
    try:
        encode_command_end("", 0)
    except ValueError as exc:
        assert str(exc) == "command_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_zero_exit_code_round_trip() -> None:
    assert decode_command_end(encode_command_end("cmd-1", 0)).exit_code == 0  # type: ignore[union-attr]


def test_positive_exit_code_round_trip() -> None:
    assert decode_command_end(encode_command_end("cmd-1", 42)).exit_code == 42  # type: ignore[union-attr]


def test_negative_exit_code_round_trip() -> None:
    assert decode_command_end(encode_command_end("cmd-1", -1)).exit_code == -1  # type: ignore[union-attr]


def test_start_decoder_no_newline() -> None:
    line = encode_command_start("cmd-1")
    assert decode_command_start(line).command_id == "cmd-1"  # type: ignore[union-attr]


def test_start_decoder_lf() -> None:
    line = encode_command_start("cmd-1") + "\n"
    assert decode_command_start(line).command_id == "cmd-1"  # type: ignore[union-attr]


def test_start_decoder_crlf() -> None:
    line = encode_command_start("cmd-1") + "\r\n"
    assert decode_command_start(line).command_id == "cmd-1"  # type: ignore[union-attr]


def test_end_decoder_no_newline() -> None:
    line = encode_command_end("cmd-1", 0)
    assert decode_command_end(line).exit_code == 0  # type: ignore[union-attr]


def test_end_decoder_lf() -> None:
    line = encode_command_end("cmd-1", 0) + "\n"
    assert decode_command_end(line).exit_code == 0  # type: ignore[union-attr]


def test_end_decoder_crlf() -> None:
    line = encode_command_end("cmd-1", 0) + "\r\n"
    assert decode_command_end(line).exit_code == 0  # type: ignore[union-attr]


def test_ordinary_stdout_start_returns_none() -> None:
    assert decode_command_start("hello world") is None


def test_ordinary_stdout_end_returns_none() -> None:
    assert decode_command_end("hello world") is None


def test_marker_in_middle_returns_none() -> None:
    assert decode_command_start(f"prefix {COMMAND_START_PREFIX}xyz") is None
    assert decode_command_end(f"prefix {COMMAND_END_PREFIX}xyz:0") is None


def test_leading_whitespace_returns_none() -> None:
    assert decode_command_start(f"  {encode_command_start('cmd-1')}") is None
    assert decode_command_end(f"  {encode_command_end('cmd-1', 0)}") is None


def test_empty_start_token_raises() -> None:
    try:
        decode_command_start(COMMAND_START_PREFIX)
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_start_base64_raises() -> None:
    try:
        decode_command_start(f"{COMMAND_START_PREFIX}!!!")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_start_utf8_raises() -> None:
    token = "//79"  # decodes to bytes 0xBE 0xFD 0xF9, invalid UTF-8
    try:
        decode_command_start(f"{COMMAND_START_PREFIX}{token}")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_empty_end_content_raises() -> None:
    try:
        decode_command_end(COMMAND_END_PREFIX)
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_missing_end_delimiter_raises() -> None:
    token = _encode_for_test("cmd-1")
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}{token}")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_empty_end_token_raises() -> None:
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}:0")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_empty_end_exit_code_raises() -> None:
    token = _encode_for_test("cmd-1")
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}{token}:")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_non_integer_exit_code_raises() -> None:
    token = _encode_for_test("cmd-1")
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}{token}:abc")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_end_base64_raises() -> None:
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}!!!:0")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_end_utf8_raises() -> None:
    token = "//79"  # decodes to bytes 0xBE 0xFD 0xF9, invalid UTF-8
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}{token}:0")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_trailing_space_on_exit_code_raises() -> None:
    token = _encode_for_test("cmd-1")
    try:
        decode_command_end(f"{COMMAND_END_PREFIX}{token}:0 ")
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_separate_start_boundaries_independent() -> None:
    a = decode_command_start(encode_command_start("cmd-1"))
    b = decode_command_start(encode_command_start("cmd-2"))
    assert a != b


def test_separate_end_boundaries_independent() -> None:
    a = decode_command_end(encode_command_end("cmd-1", 0))
    b = decode_command_end(encode_command_end("cmd-2", 1))
    assert a != b


def test_end_prefix_helper_exists() -> None:
    prefix = encode_command_end_prefix("cmd-1")
    assert isinstance(prefix, str)


def test_end_prefix_helper_returns_canonical_prefix() -> None:
    expected = f"{COMMAND_END_PREFIX}{_encode_for_test('cmd-1')}"
    assert encode_command_end_prefix("cmd-1") == expected


def test_end_prefix_contains_no_placeholder_exit_code() -> None:
    prefix = encode_command_end_prefix("cmd-1")
    assert not prefix.endswith(":0")
    assert ":" not in prefix[len(COMMAND_END_PREFIX) :]


def test_end_prefix_independent_of_exit_code_length() -> None:
    prefix = encode_command_end_prefix("cmd-1")
    for code in (0, 1, 7, 42, 12345, -1):
        marker = encode_command_end("cmd-1", code)
        assert marker.startswith(prefix)
        assert marker[len(prefix) :] == f":{code}"


def test_full_encoder_unchanged_for_zero() -> None:
    expected = f"{COMMAND_END_PREFIX}{_encode_for_test('cmd-1')}:0"
    assert encode_command_end("cmd-1", 0) == expected
    assert encode_command_end("cmd-1", 0) == encode_command_end_prefix("cmd-1") + ":0"


def test_full_encoder_unchanged_for_one() -> None:
    expected = f"{COMMAND_END_PREFIX}{_encode_for_test('cmd-1')}:1"
    assert encode_command_end("cmd-1", 1) == expected
    assert encode_command_end("cmd-1", 1) == encode_command_end_prefix("cmd-1") + ":1"


def test_full_encoder_unchanged_for_multidigit_exit_code() -> None:
    expected = f"{COMMAND_END_PREFIX}{_encode_for_test('cmd-1')}:42"
    assert encode_command_end("cmd-1", 42) == expected
    assert encode_command_end("cmd-1", 42) == encode_command_end_prefix("cmd-1") + ":42"


def test_full_encoder_unchanged_for_negative_exit_code() -> None:
    expected = f"{COMMAND_END_PREFIX}{_encode_for_test('cmd-1')}:-1"
    assert encode_command_end("cmd-1", -1) == expected
    assert encode_command_end("cmd-1", -1) == encode_command_end_prefix("cmd-1") + ":-1"


def test_parser_recognizes_successful_completion() -> None:
    assert decode_command_end(encode_command_end("cmd-1", 0)).exit_code == 0  # type: ignore[union-attr]


def test_parser_recognizes_failing_completion() -> None:
    assert decode_command_end(encode_command_end("cmd-1", 1)).exit_code == 1  # type: ignore[union-attr]


def test_command_id_preserved_exactly() -> None:
    command_id = "cmd-1"
    assert encode_command_end_prefix(command_id) == (
        f"{COMMAND_END_PREFIX}{_encode_for_test(command_id)}"
    )
    assert decode_command_end(encode_command_end(command_id, 9)).command_id == command_id  # type: ignore[union-attr]


def test_end_prefix_uses_no_encoded_marker_slicing() -> None:
    source = inspect.getsource(encode_command_end_prefix)
    assert "[:-" not in source
    assert "encode_command_end(" not in source


def test_end_prefix_uses_no_rstrip() -> None:
    source = inspect.getsource(encode_command_end_prefix)
    assert "rstrip" not in source


def test_end_prefix_uses_no_removesuffix() -> None:
    source = inspect.getsource(encode_command_end_prefix)
    assert "removesuffix" not in source


def test_end_prefix_uses_no_placeholder_split() -> None:
    source = inspect.getsource(encode_command_end_prefix)
    assert "split" not in source


def test_existing_start_marker_behavior_unchanged() -> None:
    line = encode_command_start("cmd-1")
    assert decode_command_start(line).command_id == "cmd-1"  # type: ignore[union-attr]


def test_existing_stdout_boundary_behavior_unchanged() -> None:
    assert decode_command_start("ordinary output line") is None
    assert decode_command_end("ordinary output line") is None


def test_existing_stderr_boundary_behavior_unchanged() -> None:
    assert decode_command_start("warning: something") is None
    assert decode_command_end("warning: something") is None


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.COMMAND_START_PREFIX is COMMAND_START_PREFIX
    assert peep.COMMAND_END_PREFIX is COMMAND_END_PREFIX
    assert peep.CommandStartBoundary is CommandStartBoundary
    assert peep.CommandEndBoundary is CommandEndBoundary
    assert peep.encode_command_start is encode_command_start
    assert peep.encode_command_end is encode_command_end
    assert peep.decode_command_start is decode_command_start
    assert peep.decode_command_end is decode_command_end


def _encode_for_test(command_id: str) -> str:
    import base64

    encoded = base64.urlsafe_b64encode(command_id.encode("utf-8"))
    return encoded.decode("ascii").rstrip("=")
