import csv

from common import (
    check_required_columns,
    is_false_value,
    is_excluded_cmd_code,
    is_six_digit_cmd_code,
    is_true_value,
    normalize_cmd_code,
)
from config import WORLD_CLEAN_FILES, WORLD_RAW_FILES, ensure_output_dirs


# 世界数据清洗后保留的列。
KEEP_COLUMNS = [
    "queryCmdCode",
    "typeCode",
    "refPeriodId",
    "period",
    "reporterCode",
    "flowCode",
    "partnerCode",
    "cmdCode",
    "primaryValue",
    "isReported",
    "isAggregate",
]


def should_keep_row(row):
    # 只保留原始上报数据、非聚合数据、6 位 HS 编码数据。
    if is_excluded_cmd_code(row.get("queryCmdCode", "")):
        return False

    if not is_true_value(row.get("isReported", "")):
        return False

    if not is_false_value(row.get("isAggregate", "")):
        return False

    return is_six_digit_cmd_code(row.get("cmdCode", ""))


def clean_world_file(input_path, output_path):
    # 逐行读取世界爬虫原始 CSV，筛选后只保留指定列。
    if not input_path.exists():
        raise FileNotFoundError(f"未找到世界爬虫原始文件: {input_path}")

    read_rows = 0
    output_rows = 0
    normalized_cmd_rows = 0

    with input_path.open("r", encoding="utf-8-sig", newline="") as input_file, output_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as output_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, KEEP_COLUMNS, input_path)

        writer = csv.DictWriter(output_file, fieldnames=KEEP_COLUMNS, extrasaction="ignore")
        writer.writeheader()

        for row in reader:
            read_rows += 1

            if not should_keep_row(row):
                continue

            output_row = {
                column: row.get(column, "")
                for column in KEEP_COLUMNS
            }

            query_cmd_code = normalize_cmd_code(output_row.get("queryCmdCode", ""))
            cmd_code = normalize_cmd_code(output_row.get("cmdCode", ""))

            if query_cmd_code:
                output_row["queryCmdCode"] = query_cmd_code

            if cmd_code:
                if str(output_row.get("cmdCode", "")).strip() != cmd_code:
                    normalized_cmd_rows += 1
                output_row["cmdCode"] = cmd_code

            writer.writerow(output_row)
            output_rows += 1

    return read_rows, output_rows, normalized_cmd_rows


def main():
    # 主流程：分别清洗世界进口 M 和世界出口 x 数据。
    ensure_output_dirs()

    for trade_flow, input_path in WORLD_RAW_FILES.items():
        output_path = WORLD_CLEAN_FILES[trade_flow]
        read_rows, output_rows, normalized_cmd_rows = clean_world_file(input_path, output_path)

        print(f"[{trade_flow}] 原始文件: {input_path}")
        print(f"[{trade_flow}] 清洗后文件: {output_path}")
        print(f"[{trade_flow}] 读取行数: {read_rows}")
        print(f"[{trade_flow}] 输出行数: {output_rows}")
        print(f"[{trade_flow}] cmdCode 补 0/规范化行数: {normalized_cmd_rows}")


if __name__ == "__main__":
    main()
