from collections import defaultdict
import csv

from common import check_required_columns, format_decimal, normalize_cmd_code, parse_decimal
from config import WORLD_CLEAN_FILES, WORLD_SUMMARY_FILES, ensure_output_dirs


def aggregate_world_file(input_path):
    # 按 cmdCode 汇总世界数据 primaryValue。
    if not input_path.exists():
        raise FileNotFoundError(f"未找到世界清洗后文件: {input_path}")

    totals = defaultdict(lambda: parse_decimal("0"))
    read_rows = 0
    used_rows = 0

    with input_path.open("r", encoding="utf-8-sig", newline="") as input_file:
        reader = csv.DictReader(input_file)
        check_required_columns(reader.fieldnames, ["cmdCode", "primaryValue"], input_path)

        for row in reader:
            read_rows += 1
            cmd_code = normalize_cmd_code(row.get("cmdCode", ""))

            if not cmd_code:
                continue

            totals[cmd_code] += parse_decimal(row.get("primaryValue", "0"))
            used_rows += 1

    return totals, read_rows, used_rows


def write_summary(output_path, totals):
    # 写出世界进口或出口的 cmdCode 汇总表。
    with output_path.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=["cmdCode", "primaryValue_sum"])
        writer.writeheader()

        for cmd_code in sorted(totals):
            writer.writerow({
                "cmdCode": cmd_code,
                "primaryValue_sum": format_decimal(totals[cmd_code]),
            })


def main():
    # 主流程：分别聚合 M 和 x 两个世界数据文件。
    ensure_output_dirs()

    for trade_flow, input_path in WORLD_CLEAN_FILES.items():
        output_path = WORLD_SUMMARY_FILES[trade_flow]
        totals, read_rows, used_rows = aggregate_world_file(input_path)
        write_summary(output_path, totals)

        print(f"[{trade_flow}] 输入文件: {input_path}")
        print(f"[{trade_flow}] 输出文件: {output_path}")
        print(f"[{trade_flow}] 读取行数: {read_rows}")
        print(f"[{trade_flow}] 参与聚合行数: {used_rows}")
        print(f"[{trade_flow}] 聚合后 cmdCode 数量: {len(totals)}")


if __name__ == "__main__":
    main()
