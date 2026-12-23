"""Reading the settings file, and the errors that come with getting it wrong."""

import json

import pytest

from roput_arm import config as config_module
from roput_arm.config import ConfigError, load_config, parse_config


def write(tmp_path, data):
    path = tmp_path / "roput.config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_defaults_are_usable_without_a_file():
    settings = parse_config({})
    assert settings.serial.port == "auto"
    assert settings.serial.baudrate == 115200
    assert settings.servos.safe_min == 10
    assert settings.servos.safe_max == 170
    assert settings.servos.calibration is None
    assert settings.camera_index == 0


def test_values_from_the_file_replace_the_defaults():
    settings = parse_config(
        {
            "serial": {"port": "COM4", "baudrate": 9600, "port_match": ""},
            "camera": {"index": 2},
            "servos": {"safe_range": [20, 160], "scale": {"thumb": 4.0}},
            "smoothing": {"factor": 0.25, "deadband": 0.5},
        }
    )
    assert settings.serial.port == "COM4"
    assert settings.serial.baudrate == 9600
    assert settings.camera_index == 2
    assert (settings.servos.safe_min, settings.servos.safe_max) == (20, 160)
    assert settings.servos.scale["thumb"] == pytest.approx(4.0)
    assert settings.servos.scale["index"] == pytest.approx(2.5), "unset fingers keep the default"
    assert settings.smoothing.factor == pytest.approx(0.25)


def test_an_unknown_setting_is_named():
    with pytest.raises(ConfigError, match="baudrat"):
        parse_config({"serial": {"baudrat": 9600}})


def test_an_unknown_section_is_named():
    with pytest.raises(ConfigError, match="unknown setting"):
        parse_config({"serials": {}})


@pytest.mark.parametrize(
    "data, message",
    [
        ({"serial": {"baudrate": "fast"}}, "baudrate"),
        ({"serial": {"port": ""}}, "port is empty"),
        ({"serial": {"read_timeout": 0}}, "read_timeout"),
        ({"serial": {"write_timeout": -1}}, "write_timeout"),
        ({"serial": {"reconnect_attempts": -1}}, "reconnect_attempts"),
        ({"camera": {"index": -1}}, "camera.index"),
        ({"servos": {"safe_range": [200, 10]}}, "safe_range"),
        ({"servos": {"safe_range": [10, 170, 20]}}, "safe_range"),
        ({"servos": {"scale": {"thumb": 0}}}, "scale.thumb"),
        ({"smoothing": {"factor": 0}}, "factor"),
        ({"smoothing": {"deadband": -1}}, "deadband"),
    ],
)
def test_bad_values_are_rejected_with_the_setting_named(data, message):
    with pytest.raises(ConfigError, match=message):
        parse_config(data)


def test_a_calibration_block_is_read():
    settings = parse_config(
        {
            "servos": {
                "calibration": {
                    "thumb": {"closed": 12, "open": 70},
                    "index": {"closed": 20, "open": 90},
                    "middle": {"closed": 20, "open": 90},
                    "ring": {"closed": 20, "open": 90},
                    "pinky": {"closed": 20, "open": 90},
                }
            }
        }
    )
    assert settings.servos.calibration["thumb"].closed == pytest.approx(12)
    assert settings.servos.calibration["index"].open == pytest.approx(90)


def test_an_incomplete_calibration_is_rejected():
    with pytest.raises(ConfigError, match="missing"):
        parse_config({"servos": {"calibration": {"thumb": {"closed": 1, "open": 2}}}})


def test_a_missing_file_is_reported_by_path(tmp_path):
    with pytest.raises(ConfigError, match="does not exist"):
        load_config(tmp_path / "nope.json")


def test_a_file_that_is_not_json_is_reported(tmp_path):
    path = tmp_path / "roput.config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_config(path)


def test_a_file_is_loaded_from_the_path_given(tmp_path):
    path = write(tmp_path, {"serial": {"port": "COM7"}})
    settings = load_config(path)
    assert settings.serial.port == "COM7"
    assert settings.source == str(path)


def test_the_environment_variable_names_the_file(tmp_path, monkeypatch):
    path = write(tmp_path, {"serial": {"port": "COM8"}})
    monkeypatch.setenv(config_module.ENV_VAR, str(path))
    assert load_config().serial.port == "COM8"


def test_without_a_file_or_a_variable_the_defaults_are_used(tmp_path, monkeypatch):
    monkeypatch.delenv(config_module.ENV_VAR, raising=False)
    monkeypatch.chdir(tmp_path)
    settings = load_config()
    assert settings.source == "defaults"
    assert settings.serial.port == "auto"


def test_a_file_in_the_current_directory_is_used(tmp_path, monkeypatch):
    monkeypatch.delenv(config_module.ENV_VAR, raising=False)
    monkeypatch.chdir(tmp_path)
    write(tmp_path, {"serial": {"port": "COM5"}})
    assert load_config().serial.port == "COM5"
