from collections import defaultdict
import csv

from common import (
    check_required_columns,
    format_decimal,
    is_false_value,
    is_six_digit_cmd_code,
    is_true_value,
    normalize_cmd_code,
    open_csv_with_fallback,
    parse_decimal,
)
from config import (
    USA_CLEAN_FILE,
    USA_IMPORT_SUMMARY_FILE,
    USA_RAW_FILE,
    USA_CODE,
    YEAR,
    ensure_output_dirs,
)


# 美国清洗后只保留这些列。
KEEP_COLUMNS = [
    "typeCode",
    "refYear",
    "period",
    "reporterCode",
    "flowCode",
    "partnerCode",
    "cmdCode",
    "primaryValue",
    "isReported",
    "isAggregate",
]


def row_matches(row):
    # 筛选美国指定年份进口数据：refYear=YEAR、reporterCode=美国、flowCode=M。
    if str(row.get("refYear", "")).strip() != YEAR:
        return False

    if str(row.get("reporterCode", "")).strip() != USA_CODE:
        return False

    if str(row.get("flowCode", "")).strip() != "M":
        return False

    if not is_true_value(row.get("isReported", "")):
        return False

    if not is_false_value(row.get("isAggregate", "")):
        return False

    return is_six_digit_cmd_code(row.get("cmdCode", ""))


def clean_usa_data():
    # 清洗美国原始数据，并在写出时把 cmdCode 固定为 6 位字符串。
    if not USA_RAW_FILE.exists():
        raise FileNotFoundError(f"未找到美国原始文件: {USA_RAW_FILE}")

    total_rows = 0
    kept_rows = 0
    normalized_from_5_digit_rows = 0

    with open_csv_with_fallback(USA_RAW_FILE) as input_file, USA_CLEAN_FILE.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as output_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, KEEP_COLUMNS, USA_RAW_FILE)

        writer = csv.DictWriter(output_file, fieldnames=KEEP_COLUMNS)
        writer.writeheader()

        for row in reader:
            total_rows += 1

            if not row_matches(row):
                continue

            normalized_cmd_code = normalize_cmd_code(row.get("cmdCode", ""))
            original_cmd_code = str(row.get("cmdCode", "")).strip()

            if original_cmd_code.isdigit() and len(original_cmd_code) == 5:
                normalized_from_5_digit_rows += 1

            output_row = {
                column: row.get(column, "")
                for column in KEEP_COLUMNS
            }
            output_row["cmdCode"] = normalized_cmd_code
            writer.writerow(output_row)
            kept_rows += 1

    return total_rows, kept_rows, normalized_from_5_digit_rows


def aggregate_usa_import():
    # 对清洗后的美国进口数据按 cmdCode 汇总 primaryValue。
    totals = defaultdict(lambda: parse_decimal("0"))
    total_rows = 0
    used_rows = 0

    with open_csv_with_fallback(USA_CLEAN_FILE) as input_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, ["cmdCode", "primaryValue"], USA_CLEAN_FILE)

        for row in reader:
            total_rows += 1
            cmd_code = normalize_cmd_code(row.get("cmdCode", ""))

            if not cmd_code:
                continue

            totals[cmd_code] += parse_decimal(row.get("primaryValue", "0"))
            used_rows += 1

    with USA_IMPORT_SUMMARY_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=["cmdCode", "primaryValue_sum"])
        writer.writeheader()

        for cmd_code in sorted(totals):
            writer.writerow({
                "cmdCode": cmd_code,
                "primaryValue_sum": format_decimal(totals[cmd_code]),
            })

    return total_rows, used_rows, len(totals)


def main():
    # 主流程：先清洗美国数据，再按 cmdCode 汇总美国进口额。
    ensure_output_dirs()

    total_rows, kept_rows, normalized_from_5_digit_rows = clean_usa_data()
    aggregate_rows, used_rows, cmd_code_count = aggregate_usa_import()

    print(f"美国原始文件: {USA_RAW_FILE}")
    print(f"美国清洗后文件: {USA_CLEAN_FILE}")
    print(f"美国进口汇总文件: {USA_IMPORT_SUMMARY_FILE}")
    print(f"读取美国原始行数: {total_rows}")
    print(f"美国清洗保留行数: {kept_rows}")
    print(f"从 5 位补 0 成 6 位的行数: {normalized_from_5_digit_rows}")
    print(f"参与美国聚合行数: {used_rows}/{aggregate_rows}")
    print(f"美国进口汇总 cmdCode 数量: {cmd_code_count}")


if __name__ == "__main__":
    main()
