import csv

from common import (
    check_required_columns,
    is_false_value,
    is_six_digit_cmd_code,
    is_true_value,
    normalize_cmd_code,
    open_csv_with_fallback,
)
from config import CHINA_CLEAN_FILE, CHINA_RAW_FILE, YEAR, ensure_output_dirs


# 原始 UNTD 文件列名是大写，这里统一转换成后续脚本使用的小驼峰列名。
SOURCE_TO_OUTPUT_COLUMNS = {
    "TYPE_CODE": "typeCode",
    "REF_YEAR": "refYear",
    "PERIOD": "period",
    "REPORTER_CODE": "reporterCode",
    "FLOWCODE": "flowCode",
    "PARTNER_CODE": "partnerCode",
    "CMD_CODE": "cmdCode",
    "PRIMARY_VALUE": "primaryValue",
    "IS_REPORTED": "isReported",
    "IS_AGGREGATE": "isAggregate",
}

OUTPUT_COLUMNS = [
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
    # 只保留指定年份、原始上报、非聚合、HS 六位编码数据。
    if str(row.get("REF_YEAR", "")).strip() != YEAR:
        return False

    if not is_true_value(row.get("IS_REPORTED", "")):
        return False

    if not is_false_value(row.get("IS_AGGREGATE", "")):
        return False

    return is_six_digit_cmd_code(row.get("CMD_CODE", ""))


def clean_china_data():
    # 清洗中国相关 UNTD 数据，cmdCode 写出前统一补成 6 位字符串。
    if not CHINA_RAW_FILE.exists():
        raise FileNotFoundError(f"未找到中国原始文件: {CHINA_RAW_FILE}")

    total_rows = 0
    kept_rows = 0
    normalized_from_5_digit_rows = 0

    with open_csv_with_fallback(CHINA_RAW_FILE) as input_file, CHINA_CLEAN_FILE.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as output_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, SOURCE_TO_OUTPUT_COLUMNS.keys(), CHINA_RAW_FILE)

        writer = csv.DictWriter(output_file, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()

        for row in reader:
            total_rows += 1

            if not row_matches(row):
                continue

            original_cmd_code = str(row.get("CMD_CODE", "")).strip()
            normalized_cmd_code = normalize_cmd_code(original_cmd_code)

            if original_cmd_code.isdigit() and len(original_cmd_code) == 5:
                normalized_from_5_digit_rows += 1

            output_row = {
                output_column: row.get(source_column, "")
                for source_column, output_column in SOURCE_TO_OUTPUT_COLUMNS.items()
            }
            output_row["cmdCode"] = normalized_cmd_code
            writer.writerow(output_row)
            kept_rows += 1

    print(f"中国原始文件: {CHINA_RAW_FILE}")
    print(f"中国清洗后文件: {CHINA_CLEAN_FILE}")
    print(f"读取原始行数: {total_rows}")
    print(f"清洗保留行数: {kept_rows}")
    print(f"从 5 位补 0 成 6 位的行数: {normalized_from_5_digit_rows}")


def main():
    # 主流程：创建输出目录并清洗中国数据。
    ensure_output_dirs()
    clean_china_data()


if __name__ == "__main__":
    main()
