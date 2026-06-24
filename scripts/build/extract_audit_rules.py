"""Extract audit rules from 标书审核梳理.docx into skills references config."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml
from docx import Document

CROSS_RULES = {
    "有效期一致性",
    "有效期超过90天",
    "有效期缺失",
    "投标保证金承诺",
    "招标代理服务费承诺",
    "应标主体资格不符合",
    "售后政策不符合公司政策",
    "剩余保质期要求过高",
    "账期超常规",
    "税务条款",
    "招标文件中有合同模板",
}

TENDER_RULES = {
    "投标保证金承诺",
    "招标代理服务费承诺",
    "应标主体资格不符合",
    "售后政策不符合公司政策",
    "剩余保质期要求过高",
    "账期超常规",
    "税务条款",
    "招标文件中有合同模板",
}

RULE_ID_MAP = {
    "有效期一致性": "validity_consistency",
    "有效期超过90天": "validity_over_90_days",
    "有效期缺失": "validity_missing",
    "投标保证金承诺": "bid_deposit_commitment",
    "招标代理服务费承诺": "agency_fee_commitment",
    "应标主体资格不符合": "entity_qualification_mismatch",
    "标书主体名称不一致": "entity_name_inconsistent",
    "营业执照非最新版": "business_license_outdated",
    "法人身份证地址未打码": "legal_id_address_not_masked",
    "资质文件过期": "qualification_expired",
    "品牌授权书过期": "brand_authorization_expired",
    "案例合同/发票未脱敏": "case_contract_invoice_not_masked",
    "频道/产品/门店/品牌列举无兜底": "channel_list_no_disclaimer",
    "价格比价承诺绝对化": "absolute_price_comparison",
    "增值服务承诺绝对化": "absolute_value_added_service",
    "保险产品兑换承诺": "insurance_product_redemption",
    "星巴克在线点餐服务": "starbucks_online_ordering",
    "卡券产品有效期超过36个月": "coupon_validity_over_36_months",
    "补差路径非微信/支付宝": "supplement_payment_path_invalid",
    "客服承诺超出公司政策": "customer_service_over_policy",
    "售后政策不符合公司政策": "after_sales_over_policy",
    "剩余保质期要求过高": "remaining_shelf_life_over_policy",
    "物流要求非常规": "logistics_non_standard",
    "空白报价单": "blank_quotation",
    "账期超常规": "payment_terms_over_policy",
    "税务条款": "tax_clauses",
    "招标文件中有合同模板": "contract_template_in_tender",
    "格式/空白页/错别字/页码错误": "format_errors",
    "材料真实性承诺": "material_authenticity_commitment",
    "廉洁承诺": "integrity_commitment",
    "保密承诺": "confidentiality_commitment",
}

THRESHOLDS_BY_RULE = {
    "validity_over_90_days": {"max_days": 90},
    "coupon_validity_over_36_months": {"max_months": 36},
    "supplement_payment_path_invalid": {"allowed": ["微信", "支付宝"]},
    "customer_service_over_policy": {
        "normal_hours": 12,
        "vip_hours": 24,
        "service_hours": "09:00-21:00",
    },
    "remaining_shelf_life_over_policy": {"domestic": "2/3", "imported": "1/2"},
}

CATEGORY_KEYWORDS = {
    "程序与时效类风险": {
        "tender": ["投标有效期", "报价有效期", "授权有效期", "保证金", "代理服务费"],
        "bid": ["投标有效期", "响应有效期", "报价有效期", "法人代表授权有效期"],
    },
    "主体与资格类风险": {
        "tender": ["独立法人", "应标主体", "资格"],
        "bid": ["分公司", "授权书", "营业执照", "法人", "资质", "品牌授权", "案例", "发票"],
    },
    "技术与服务承诺类风险": {
        "tender": ["售后", "保质期", "物流"],
        "bid": ["频道", "产品", "价格", "增值", "保险", "星巴克", "卡券", "补差", "客服", "售后", "保质期", "物流"],
    },
    "财务类风险": {
        "tender": ["账期", "保证金", "保函", "税率", "开票"],
        "bid": ["报价", "账期", "保证金", "保函", "税率", "开票"],
    },
    "合同风险": {
        "tender": ["合同模板", "合同条款"],
        "bid": ["合同模板", "合同条款", "偏离"],
    },
    "文件格式风险": {
        "tender": [],
        "bid": ["目录", "页码", "空白页", "错别字"],
    },
    "销售个人承诺类风险": {
        "tender": ["廉洁", "保密"],
        "bid": ["材料", "廉洁", "保密", "承诺"],
    },
}


def _slugify(risk_point: str) -> str:
    if risk_point in RULE_ID_MAP:
        return RULE_ID_MAP[risk_point]
    slug = re.sub(r"[^\w]+", "_", risk_point, flags=re.UNICODE).strip("_").lower()
    return slug or "rule"


def _assign_skill(risk_point: str) -> str:
    if risk_point in CROSS_RULES:
        return "cross"
    if risk_point in TENDER_RULES:
        return "tender"
    return "standalone"


def _extract_keywords(text: str) -> list[str]:
    if not text:
        return []
    parts = re.split(r"[，,、；;。\n""\"''（）()：:]+", text)
    keywords: list[str] = []
    for part in parts:
        token = part.strip()
        if len(token) >= 2 and token not in keywords:
            keywords.append(token)
    return keywords[:12]


def _normalize_category(title: str) -> str:
    return title.strip()


def extract_audit_rules(docx_path: Path) -> list[dict]:
    document = Document(str(docx_path))
    categories = [
        _normalize_category(p.text)
        for p in document.paragraphs
        if re.match(r"^[一二三四五六七八九十]、", p.text.strip())
    ]
    rules: list[dict] = []

    for table_index, table in enumerate(document.tables):
        category = categories[table_index] if table_index < len(categories) else f"类别{table_index + 1}"
        category_kw = CATEGORY_KEYWORDS.get(category, {"tender": [], "bid": []})

        for row in table.rows[1:]:
            cells = [cell.text.strip() for cell in row.cells]
            if len(cells) < 4 or not cells[0]:
                continue

            risk_point = cells[0]
            identification_text = cells[1]
            output_text = cells[2]
            basis = cells[3]

            rule_id = _slugify(risk_point)
            identification_keywords = _extract_keywords(identification_text)
            tender_keywords = list(
                dict.fromkeys(identification_keywords + category_kw["tender"])
            )[:15]
            bid_keywords = list(dict.fromkeys(identification_keywords + category_kw["bid"]))[:15]

            output_pass = "与招标文件要求保持一致，无需审批。"
            output_fail = output_text.strip().strip('"').strip("\u201c\u201d")

            rule = {
                "id": rule_id,
                "category": category,
                "risk_point": risk_point,
                "skill": _assign_skill(risk_point),
                "identification": {
                    "text": identification_text,
                    "keywords": identification_keywords,
                },
                "output_pass": output_pass,
                "output_fail": output_fail,
                "basis": basis,
                "retrieval": {
                    "tender_keywords": tender_keywords,
                    "bid_keywords": bid_keywords,
                },
            }
            thresholds = THRESHOLDS_BY_RULE.get(rule_id)
            if thresholds:
                rule["thresholds"] = thresholds
            rules.append(rule)

    return rules


def main() -> None:
    from scripts.bundle_paths import audit_rules_path

    parser = argparse.ArgumentParser(description="Extract audit rules from docx")
    parser.add_argument("--input", default="标书审核梳理.docx")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    rules = extract_audit_rules(Path(args.input))
    output_path = Path(args.output) if args.output else audit_rules_path()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        yaml.dump(rules, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    print(f"Wrote {len(rules)} rules to {output_path}")


if __name__ == "__main__":
    main()
