from pathlib import Path

import yaml

from scripts.lib.remediation import format_responsible, resolve_script


def test_resolve_script_from_ref(tmp_path):
    scripts_file = tmp_path / "scripts.yaml"
    scripts_file.write_text(
        yaml.dump({"scripts": {"bid_deposit": {"text": "保证金话术"}}}, allow_unicode=True),
        encoding="utf-8",
    )
    rule = {"remediation": {"script_ref": "bid_deposit", "script": None}}
    assert resolve_script(rule, scripts_file) == "保证金话术"


def test_format_responsible_with_escalate():
    rem = {"responsible": "销售同事", "escalate_to": "韩之笑"}
    assert format_responsible(rem) == "销售同事 → 韩之笑"


def test_format_responsible_without_escalate():
    rem = {"responsible": "销售同事", "escalate_to": None}
    assert format_responsible(rem) == "销售同事"
