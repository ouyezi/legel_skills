"""Extract after-sales policy from docx into skills references after-sales-policy.yaml."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml
from docx import Document

CATEGORY_TITLES = {
    "家电百货": "家电百货",
    "食品生鲜水果": "食品生鲜水果",
    "蛋糕类商品": "蛋糕类商品",
    "东方福利网年节礼包售后政策": "年节礼包",
}

ISSUE_PATTERN = re.compile(r"^(.+?)[:：]\s*$")
PERIOD_PATTERN = re.compile(
    r"(商品自签收|签收|配送当天|下单成功后|客户下单|针对|仅限|若|除|配送前一天|活鲜商品|其它|其他|普通配送|精准配送|未按时|物流单号|客户收到的|下单详细|配送轻微|配送严重|订单提前|订单未送达|水果|大闸蟹|冻品|蛋糕|礼包|临保|过保|无法发货|包装损坏|错发|漏发|物流延迟|私放代收点|虚假物流|七天无理由|食用后|变质|过期|内含异物|受到污染|蛋糕破损|蛋糕漏发|蛋糕错发|发货延迟|配送轻微延迟|配送严重延迟)"
)


def _is_category_title(text: str) -> str | None:
    stripped = text.strip()
    if stripped in CATEGORY_TITLES:
        return CATEGORY_TITLES[stripped]
    if stripped.endswith("售后政策") and stripped != "东方福利网年节礼包售后政策":
        return None
    return None


def _is_issue_header(text: str) -> str | None:
    stripped = text.strip()
    if not stripped:
        return None
    if stripped in CATEGORY_TITLES or stripped.endswith("售后政策"):
        return None
    if "：" in stripped or ":" in stripped:
        issue = re.split(r"[:：]", stripped, maxsplit=1)[0].strip()
        if issue and len(issue) <= 30:
            return issue
    if stripped in {"商品", "发货", "质量问题", "食品安全相关", "发货物流问题", "蛋糕破损", "包装配件异常", "食品安全问题", "发货问题", "配送问题", "礼包收货破损", "礼包发货错漏", "礼包商品变质", "礼包发货延迟", "七天无理由退换货"}:
        return stripped
    return None


def _looks_like_window(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if _is_category_title(stripped):
        return False
    if _is_issue_header(stripped) and "：" not in stripped and ":" not in stripped:
        return False
    return bool(PERIOD_PATTERN.search(stripped) or "可申请" in stripped or "运费" in stripped or "赔付" in stripped or "退款" in stripped or "补发" in stripped)


def extract_after_sales_policy(docx_path: Path) -> dict:
    document = Document(str(docx_path))
    categories: list[dict] = []
    current_category: dict | None = None
    current_scenario: dict | None = None

    def start_category(name: str) -> None:
        nonlocal current_category, current_scenario
        current_category = {"name": name, "scenarios": []}
        categories.append(current_category)
        current_scenario = None

    def start_scenario(issue: str) -> None:
        nonlocal current_scenario
        if current_category is None:
            start_category("未分类")
        current_scenario = {"issue": issue, "windows": []}
        current_category["scenarios"].append(current_scenario)

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text or text == "东方福利网售后政策":
            continue

        category_name = _is_category_title(text)
        if category_name:
            start_category(category_name)
            continue

        issue = _is_issue_header(text)
        if issue and (text.endswith("：") or text.endswith(":") or text in {
            "商品", "发货", "质量问题", "食品安全相关", "发货物流问题",
            "蛋糕破损", "包装配件异常", "食品安全问题", "发货问题", "配送问题",
            "礼包收货破损", "礼包发货错漏", "礼包商品变质", "礼包发货延迟",
            "七天无理由退换货",
        }):
            start_scenario(issue)
            continue

        if _looks_like_window(text):
            if current_scenario is None:
                start_scenario("通用")
            period = text
            remedy = text
            if current_scenario is not None:
                current_scenario["windows"].append({"period": period, "remedy": remedy})

    return {"categories": categories}


def main() -> None:
    from scripts.bundle_paths import after_sales_policy_path

    parser = argparse.ArgumentParser(description="Extract after-sales policy from docx")
    parser.add_argument("--input", default="东方福利网售后政策.docx")
    parser.add_argument("--output", default=str(after_sales_policy_path()))
    args = parser.parse_args()

    data = extract_after_sales_policy(Path(args.input))
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        yaml.dump(data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    print(f"Wrote {len(data['categories'])} categories to {output_path}")


if __name__ == "__main__":
    main()
