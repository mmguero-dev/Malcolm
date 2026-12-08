#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Checks on individual config item definitions that every front end relies on."""

from scripts.installer.core.malcolm_config import MalcolmConfig
from scripts.installer.configs.constants.configuration_item_keys import KEY_CONFIG_ITEM_FILE_CARVE_HTTP_SERVE_ENCRYPT_KEY
from scripts.malcolm_constants import WidgetType


def test_password_widgets_are_password_items():
    """The TUI/DUI mask by is_password and the GUI by widget type, so they have to agree."""
    cfg = MalcolmConfig()
    unmasked = [
        key
        for key, item in cfg.get_all_config_items().items()
        if item.widget_type == WidgetType.PASSWORD and not item.is_password
    ]
    assert unmasked == []


def test_preserved_file_password_is_masked_in_logs():
    cfg = MalcolmConfig()
    assert cfg.loggable_value(KEY_CONFIG_ITEM_FILE_CARVE_HTTP_SERVE_ENCRYPT_KEY, "hunter2") == "********"


def test_syslog_ports_take_zero_for_disabled_or_a_port_number():
    import pytest

    from scripts.installer.configs.constants.configuration_item_keys import (
        KEY_CONFIG_ITEM_SYSLOG_TCP_PORT,
        KEY_CONFIG_ITEM_SYSLOG_UDP_PORT,
    )
    from scripts.installer.utils.exceptions import ConfigValueValidationError

    cfg = MalcolmConfig()
    for key in (KEY_CONFIG_ITEM_SYSLOG_TCP_PORT, KEY_CONFIG_ITEM_SYSLOG_UDP_PORT):
        for good in (0, 514, 65535):
            cfg.set_value(key, good)
            assert cfg.get_value(key) == good
        for bad in (-1, 65536, True, "514"):
            with pytest.raises(ConfigValueValidationError):
                cfg.set_value(key, bad)


def test_settings_file_with_a_non_object_root_is_a_clean_error(tmp_path):
    import pytest

    from scripts.installer.utils.exceptions import FileOperationError
    from scripts.installer.utils.settings_file_handler import SettingsFileHandler

    settings = tmp_path / "settings.json"
    settings.write_text("[1, 2, 3]")
    with pytest.raises(FileOperationError):
        SettingsFileHandler(MalcolmConfig()).load_from_file(str(settings))
