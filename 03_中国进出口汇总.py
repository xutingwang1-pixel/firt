from collections import defaultdict
import csv

from common import (
    check_required_columns,
    format_decimal,
    normalize_cmd_code,
    open_csv_with_fallback,
    parse_decimal,
)
from config import (
    CHINA_CLEAN_FILE,
    CHINA_CODE,
    CHINA_EXPORT_SUMMARY_FILE,
    CHINA_IMPORT_SUMMARY_FILE,
    ensure_output_dirs,
)


REQUIRED_COLUMNS = ["reporterCode", "flowCode", "partnerCode", "cmdCode", "primaryValue"]


def is_china_import(row):
    # 中国进口额：
    # 1. flowCode=X 且 partnerCode=156
    # 2. flowCode=M 且 reporterCode=156
    flow_code = str(row.get("flowCode", "")).strip()
    partner_code = str(row.get("partnerCode", "")).strip()
    reporter_code = str(row.get("reporterCode", "")).strip()

    return (
        flow_code == "X"
        and partner_code == CHINA_CODE
    ) or (
        flow_code == "M"
        and reporter_code == CHINA_CODE
    )


def is_china_export(row):
    # 中国出口额：
    # 1. flowCode=M 且 partnerCode=156
    # 2. flowCode=X 且 reporterCode=156
    flow_code = str(row.get("flowCode", "")).strip()
    partner_code = str(row.get("partnerCode", "")).strip()
    reporter_code = str(row.get("reporterCode", "")).strip()

    return (
        flow_code == "M"
        and partner_code == CHINA_CODE
    ) or (
        flow_code == "X"
        and reporter_code == CHINA_CODE
    )


def aggregate_by_rule(match_rule):
    # 按指定规则筛选中国进口或出口数据，再按 cmdCode 汇总 primaryValue。
    totals = defaultdict(lambda: parse_decimal("0"))
    total_rows = 0
    matched_rows = 0

    with open_csv_with_fallback(CHINA_CLEAN_FILE) as input_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, REQUIRED_COLUMNS, CHINA_CLEAN_FILE)

        for row in reader:
            total_rows += 1

            if not match_rule(row):
                continue

            cmd_code = normalize_cmd_code(row.get("cmdCode", ""))

            if not cmd_code:
                continue

            totals[cmd_code] += parse_decimal(row.get("primaryValue", "0"))
            matched_rows += 1

    return totals, total_rows, matched_rows


def write_summary(output_path, totals):
    # 写出 cmdCode 汇总表。
    with output_path.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=["cmdCode", "primaryValue_sum"])
        writer.writeheader()

        for cmd_code in sorted(totals):
            writer.writerow({
                "cmdCode": cmd_code,
                "primaryValue_sum": format_decimal(totals[cmd_code]),
            })


def main():
    # 主流程：分别计算中国进口额和中国出口额。
    ensure_output_dirs()

    import_totals, import_total_rows, import_matched_rows = aggregate_by_rule(is_china_import)
    export_totals, export_total_rows, export_matched_rows = aggregate_by_rule(is_china_export)

    write_summary(CHINA_IMPORT_SUMMARY_FILE, import_totals)
    write_summary(CHINA_EXPORT_SUMMARY_FILE, export_totals)

    print(f"中国清洗后文件: {CHINA_CLEAN_FILE}")
    print(f"中国进口汇总文件: {CHINA_IMPORT_SUMMARY_FILE}")
    print(f"中国出口汇总文件: {CHINA_EXPORT_SUMMARY_FILE}")
    print(f"中国进口参与聚合行数: {import_matched_rows}/{import_total_rows}")
    print(f"中国进口 cmdCode 数量: {len(import_totals)}")
    print(f"中国出口参与聚合行数: {export_matched_rows}/{export_total_rows}")
    print(f"中国出口 cmdCode 数量: {len(export_totals)}")


if __name__ == "__main__":
    main()
