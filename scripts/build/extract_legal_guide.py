"""Extract legal review guide tables into config YAML files."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml
from docx import Document

SCRIPT_KEY_MAP = {
    "独立主体": "entity_branch",
    "投标保证金/磋商保证金": "bid_deposit",
    "廉洁承诺": "integrity_commitment",
    "保密承诺": "confidentiality_commitment",
    "无采购合同": "no_contract_template",
    "有采购合同 可修改": "contract_template_negotiable",
    "有采购合同 无偏离": "contract_template_no_deviation",
    "销售自行确认": "material_authenticity",
    "案例合同、发票": "case_contract_invoice",
    "产品、门店、品牌列举": "channel_list_disclaimer",
    "细节提示": "format_detail_reminder",
}

RULE_REMEDIATION_MAP: dict[str, dict] = {
    "validity_consistency": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "核对招标与标书有效期字段是否一致",
        "script_ref": None,
    },
    "validity_over_90_days": {
        "responsible": "销售同事",
        "escalate_to": "VP",
        "action": "退回销售同事修改有效期，或提供 VP 邮件审批截图",
        "script_ref": None,
    },
    "validity_missing": {
        "responsible": "销售同事",
        "escalate_to": "VP",
        "action": "退回销售同事补充有效期，或提供 VP 审批截图",
        "script_ref": None,
    },
    "bid_deposit_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "在流程中提示销售补充履约话术",
        "script_ref": "bid_deposit",
    },
    "agency_fee_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "提示销售注意招标代理服务费按公司政策执行",
        "script_ref": None,
    },
    "entity_qualification_mismatch": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "请销售与招标单位确认应标主体，必要时改用总公司或补授权书",
        "script_ref": "entity_branch",
    },
    "entity_name_inconsistent": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "退回销售全文检查客户抬头与落款主体一致性",
        "script_ref": "format_detail_reminder",
    },
    "business_license_outdated": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "至钉盘下载最新营业执照替换标书中的旧版",
        "script_ref": None,
    },
    "legal_id_address_not_masked": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "建议打码；客户硬性要求不打码时流程备注说明",
        "script_ref": None,
    },
    "qualification_expired": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "删除过期资质或至钉盘下载最新版本",
        "script_ref": None,
    },
    "brand_authorization_expired": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "更新过期品牌授权书",
        "script_ref": None,
    },
    "case_contract_invoice_not_masked": {
        "responsible": "销售同事",
        "escalate_to": "赵光霞",
        "action": "案例/发票数量单价打码；客户要求不打码时提供证据截图征询确认",
        "script_ref": "case_contract_invoice",
    },
    "channel_list_no_disclaimer": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "补充产品/门店/品牌调整兜底备注",
        "script_ref": "channel_list_disclaimer",
    },
    "absolute_price_comparison": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "按识别类型补充限定条件话术或删除绝对化表述",
        "script_ref": None,
    },
    "absolute_value_added_service": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "确认增值服务符合公司政策并增加兜底条款",
        "script_ref": None,
    },
    "insurance_product_redemption": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "删除保险产品兑换承诺，仅可列举保险频道",
        "script_ref": None,
    },
    "starbucks_online_ordering": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "删除星巴克在线点餐表述，建议增加品牌下架替换方案",
        "script_ref": None,
    },
    "coupon_validity_over_36_months": {
        "responsible": "销售同事",
        "escalate_to": "皮轩铭团队",
        "action": "修改卡券有效期至36个月内，或提交 Andy 审批截图",
        "script_ref": None,
    },
    "supplement_payment_path_invalid": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "修改补差路径为微信或支付宝",
        "script_ref": None,
    },
    "customer_service_over_policy": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "征询业务部门确认客服承诺是否可实现",
        "script_ref": None,
    },
    "after_sales_over_policy": {
        "responsible": "销售同事",
        "escalate_to": "刘洋",
        "action": "征询业务部门确认售后承诺是否可实现",
        "script_ref": None,
    },
    "remaining_shelf_life_over_policy": {
        "responsible": "销售同事",
        "escalate_to": "茅倍榕",
        "action": "征询业务部门确认剩余保质期承诺是否可实现",
        "script_ref": None,
    },
    "logistics_non_standard": {
        "responsible": "销售同事",
        "escalate_to": "徐帅团队",
        "action": "征询业务部门确认非常规物流要求是否可实现",
        "script_ref": None,
    },
    "blank_quotation": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "补充或删除空白报价单；无法处理时提供邮件审批并承诺不突破底价",
        "script_ref": None,
    },
    "账期超常规_履约保证金_银行保函": {
        "responsible": "销售同事",
        "escalate_to": "韩之笑",
        "action": "征询财务同事确认账期/履约保证金/保函是否符合公司政策",
        "script_ref": None,
    },
    "tax_clauses": {
        "responsible": "销售同事",
        "escalate_to": "汪中漪",
        "action": "征询财务同事确认税务/开票条款",
        "script_ref": None,
    },
    "contract_template_in_tender": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "与客户确认合同是否可中标后协商修改；需逐条响应时发起合同预审",
        "script_ref": "contract_template_negotiable",
    },
    "format_errors": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "销售自行全文检查格式、页码、错别字与空白页",
        "script_ref": "format_detail_reminder",
    },
    "material_authenticity_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "请销售在流程中确认材料真实性承诺",
        "script_ref": "material_authenticity",
    },
    "integrity_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "请销售在流程中回复廉洁履约承诺",
        "script_ref": "integrity_commitment",
    },
    "confidentiality_commitment": {
        "responsible": "销售同事",
        "escalate_to": None,
        "action": "请销售在流程中回复保密履约承诺",
        "script_ref": "confidentiality_commitment",
    },
}


def extract_contacts(docx_path: Path) -> list[dict]:
    doc = Document(str(docx_path))
    table = doc.tables[0]
    contacts = []
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 2 or not cells[0]:
            continue
        contacts.append({
            "keyword": cells[0],
            "contact": cells[1],
            "notes": cells[2] if len(cells) > 2 else "",
        })
    return contacts


def extract_scripts(docx_path: Path) -> dict[str, dict]:
    doc = Document(str(docx_path))
    table = doc.tables[1]
    scripts: dict[str, dict] = {}
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells[:2]]
        if len(cells) < 2 or not cells[0]:
            continue
        scene, text = cells[0], cells[1]
        key = SCRIPT_KEY_MAP.get(scene, re.sub(r"\W+", "_", scene))
        scripts[key] = {"scene": scene, "text": text}
    return scripts


def merge_remediation_into_rules(rules_path: Path, scripts: dict[str, dict]) -> None:
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    for rule in rules:
        rid = rule["id"]
        if rid in RULE_REMEDIATION_MAP:
            rem = dict(RULE_REMEDIATION_MAP[rid])
            if rem.get("script_ref"):
                ref = rem["script_ref"]
                rem["script"] = scripts.get(ref, {}).get("text", rule.get("output_fail", ""))
            else:
                rem["script"] = rule.get("output_fail", "")
            rule["remediation"] = rem
        else:
            rule["remediation"] = {
                "responsible": "销售同事",
                "escalate_to": None,
                "action": rule.get("output_fail", "请按法务审核规则处理"),
                "script_ref": None,
                "script": rule.get("output_fail"),
            }
    rules_path.write_text(
        yaml.dump(rules, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def main() -> None:
    from scripts.bundle_paths import (
        after_sales_policy_path,
        audit_rules_path,
        escalation_contacts_path,
        standard_scripts_path,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="【标书、销售相关】法务审核指南.docx")
    parser.add_argument("--contacts-out", default=str(escalation_contacts_path()))
    parser.add_argument("--scripts-out", default=str(standard_scripts_path()))
    parser.add_argument("--rules", default=str(audit_rules_path()))
    args = parser.parse_args()

    src = Path(args.input)
    contacts = extract_contacts(src)
    scripts = extract_scripts(src)

    Path(args.contacts_out).write_text(
        yaml.dump({"contacts": contacts}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    Path(args.scripts_out).write_text(
        yaml.dump({"scripts": scripts}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    merge_remediation_into_rules(Path(args.rules), scripts)
    print(f"Wrote {len(contacts)} contacts, {len(scripts)} scripts, updated rules")


if __name__ == "__main__":
    main()
