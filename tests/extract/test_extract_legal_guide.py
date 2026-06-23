from pathlib import Path

import pytest

from scripts.build.extract_legal_guide import extract_contacts, extract_scripts

GUIDE = Path("【标书、销售相关】法务审核指南.docx")


@pytest.mark.skipif(not GUIDE.exists(), reason="legal guide docx not present")
def test_extract_contacts_count():
    contacts = extract_contacts(GUIDE)
    assert len(contacts) >= 14
    keywords = {c["keyword"] for c in contacts}
    assert "售后政策" in keywords
    assert "账期" in keywords


@pytest.mark.skipif(not GUIDE.exists(), reason="legal guide docx not present")
def test_extract_scripts_count():
    scripts = extract_scripts(GUIDE)
    assert len(scripts) >= 10
    assert "bid_deposit" in scripts
    assert "entity_branch" in scripts
