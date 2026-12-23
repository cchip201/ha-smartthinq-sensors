"""Importing every platform module, and building a DeviceInfo, must log no Home Assistant removal warning.

Home Assistant reports a deprecated constant, alias, entity property or DeviceInfo key the first time
it is used, so the check runs in a fresh interpreter: modules other tests imported earlier would
hide the import-time reports. It covers removals dated 2027.5 to 2027.12 that are reported at import
or while a DeviceInfo is built. It does not cover the `via_device` removal (2027.8.0): the device
registry reports that one when a sub-device is registered, which this test does not do.
"""

from pathlib import Path
import subprocess
import sys
import textwrap

import pytest

from homeassistant.helpers import typing as ha_typing

pytestmark = pytest.mark.skipif(
    not hasattr(ha_typing, "Undefined"),
    reason="the replacements (Undefined, native_* temperatures, async_get_device_by_identifier) arrived with Home Assistant 2026.12",
)

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = textwrap.dedent(
    """
    import importlib
    import logging

    found = []

    class Grab(logging.Handler):
        def emit(self, record):
            message = record.getMessage()
            if "deprecated" in message or "2027" in message:
                found.append(message)

    logging.getLogger().addHandler(Grab())
    logging.getLogger().setLevel(logging.DEBUG)

    import homeassistant.core  # noqa: F401

    pkg = "custom_components.smartthinq_sensors"
    for name in (
        "",
        ".config_flow",
        ".diagnostics",
        ".binary_sensor",
        ".button",
        ".climate",
        ".fan",
        ".humidifier",
        ".light",
        ".number",
        ".select",
        ".sensor",
        ".switch",
        ".water_heater",
    ):
        importlib.import_module(pkg + name)

    from custom_components.smartthinq_sensors import LGEDevice
    from custom_components.smartthinq_sensors.wideq import DeviceType

    dev = object.__new__(LGEDevice)
    dev._device_id = "dev-1"
    dev._name = "Washer"
    dev._model = "WM1"
    dev._type = DeviceType.WASHER
    dev._firmware = "1.2.3"
    dev._mac = "aa:bb:cc:dd:ee:ff"
    dev._root_dev_id = None
    plain = dev.device_info.as_dict()
    dev._root_dev_id = "root-1"
    child = dev.device_info.as_dict()

    for message in found:
        print("DEPRECATED " + message)
    print("PLAIN " + repr(sorted(plain)))
    print("CHILD " + repr(sorted(child)))
    """
)


def _run() -> list[str]:
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return result.stdout.splitlines()


def test_no_removal_warnings_on_import_or_device_info() -> None:
    lines = _run()
    assert [line for line in lines if line.startswith("DEPRECATED ")] == []


def test_device_info_keeps_its_fields() -> None:
    lines = _run()
    assert (
        "PLAIN ['connections', 'identifiers', 'manufacturer', 'model', 'name', 'sw_version']"
        in lines
    )
    assert (
        "CHILD ['identifiers', 'manufacturer', 'model', 'name', 'sw_version', 'via_device']"
        in lines
    )
