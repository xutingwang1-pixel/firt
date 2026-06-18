import csv

from common import find_cmd_code_column, is_excluded_cmd_code, normalize_cmd_code, open_csv_with_fallback
from config import (
    CHINA_CLEAN_FILE,
    CHINA_EXPORT_SUMMARY_FILE,
    CHINA_IMPORT_SUMMARY_FILE,
    COMMON_CMD_CODE_FOR_CRAWLER_FILE,
    FIVE_TABLE_DETAIL_FILE,
    INDICATOR_RESULT_FILE,
    USA_CLEAN_FILE,
    USA_IMPORT_SUMMARY_FILE,
    WORLD_CLEAN_FILES,
    WORLD_SUMMARY_FILES,
)


# 需要检查 cmdCode 格式的主要输出文件。
CHECK_FILES = [
    USA_CLEAN_FILE,
    USA_IMPORT_SUMMARY_FILE,
    CHINA_CLEAN_FILE,
    CHINA_IMPORT_SUMMARY_FILE,
    CHINA_EXPORT_SUMMARY_FILE,
    COMMON_CMD_CODE_FOR_CRAWLER_FILE,
    WORLD_CLEAN_FILES["M"],
    WORLD_CLEAN_FILES["x"],
    WORLD_SUMMARY_FILES["M"],
    WORLD_SUMMARY_FILES["x"],
    FIVE_TABLE_DETAIL_FILE,
    INDICATOR_RESULT_FILE,
]


def inspect_cmd_code_file(csv_path):
    # 检查单个 CSV 的 cmdCode 是否存在 5 位数字、排除编码、空值、非数字等异常。
    if not csv_path.exists():
        return {
            "file": csv_path.name,
            "exists": "否",
            "rows": 0,
            "zero_prefix_rows": 0,
            "five_digit_rows": 0,
            "excluded_rows": 0,
            "invalid_rows": 0,
        }

    rows = 0
    zero_prefix_rows = 0
    five_digit_rows = 0
    excluded_rows = 0
    invalid_rows = 0

    with open_csv_with_fallback(csv_path) as input_file:
        reader = csv.DictReader(input_file)
        cmd_code_column = find_cmd_code_column(reader.fieldnames)

        if not cmd_code_column:
            return {
                "file": csv_path.name,
                "exists": "是",
                "rows": 0,
                "zero_prefix_rows": 0,
                "five_digit_rows": 0,
                "excluded_rows": 0,
                "invalid_rows": "没有cmdCode列",
            }

        for row in reader:
            rows += 1
            raw_cmd_code = str(row.get(cmd_code_column, "")).strip()
            normalized_cmd_code = normalize_cmd_code(raw_cmd_code)

            if raw_cmd_code.isdigit() and len(raw_cmd_code) == 5:
                five_digit_rows += 1

            if is_excluded_cmd_code(raw_cmd_code):
                excluded_rows += 1
                continue

            if not normalized_cmd_code:
                invalid_rows += 1
                continue

            if normalized_cmd_code.startswith("0"):
                zero_prefix_rows += 1

    return {
        "file": csv_path.name,
        "exists": "是",
        "rows": rows,
        "zero_prefix_rows": zero_prefix_rows,
        "five_digit_rows": five_digit_rows,
        "excluded_rows": excluded_rows,
        "invalid_rows": invalid_rows,
    }


def main():
    # 主流程：逐个检查主要输出文件中的 cmdCode 格式。
    print("cmdCode 格式检查结果：")
    print("文件, 是否存在, 行数, 0开头行数, 仍是5位的行数, 排除编码行数, 异常行数")

    for csv_path in CHECK_FILES:
        result = inspect_cmd_code_file(csv_path)
        print(
            f"{result['file']}, {result['exists']}, {result['rows']}, "
            f"{result['zero_prefix_rows']}, {result['five_digit_rows']}, "
            f"{result['excluded_rows']}, {result['invalid_rows']}"
        )


if __name__ == "__main__":
    main()
