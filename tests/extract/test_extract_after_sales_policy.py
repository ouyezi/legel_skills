from pathlib import Path

import yaml

from scripts.build.extract_after_sales_policy import extract_after_sales_policy

POLICY_DOCX = Path("/Users/tongqianni/xlab/legel_skills/东方福利网售后政策.docx")


def test_extract_after_sales_policy_categories():
    data = extract_after_sales_policy(POLICY_DOCX)
    names = {c["name"] for c in data["categories"]}
    assert "家电百货" in names
    assert "食品生鲜水果" in names
    assert "蛋糕类商品" in names
    assert "年节礼包" in names


def test_extract_after_sales_policy_has_scenarios():
    data = extract_after_sales_policy(POLICY_DOCX)
    appliance = next(c for c in data["categories"] if c["name"] == "家电百货")
    assert len(appliance["scenarios"]) >= 3
    assert "windows" in appliance["scenarios"][0]
