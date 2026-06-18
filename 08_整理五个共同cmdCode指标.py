from decimal import Decimal
import csv

from common import format_decimal, read_summary_table
from config import (
    CHINA_EXPORT_SUMMARY_FILE,
    CHINA_IMPORT_SUMMARY_FILE,
    FIVE_TABLE_CHECK_FILE,
    FIVE_TABLE_DETAIL_FILE,
    FIVE_TABLE_TOTAL_FILE,
    USA_IMPORT_SUMMARY_FILE,
    WORLD_SUMMARY_FILES,
    ensure_output_dirs,
)


# 五个已经计算好的汇总表。
INPUT_TABLES = {
    "美国进口额": USA_IMPORT_SUMMARY_FILE,
    "中国进口额": CHINA_IMPORT_SUMMARY_FILE,
    "中国出口额": CHINA_EXPORT_SUMMARY_FILE,
    "世界进口额": WORLD_SUMMARY_FILES["M"],
    "世界出口额": WORLD_SUMMARY_FILES["x"],
}


def find_common_cmd_codes(indicator_tables):
    # 只保留五张表都共同存在的 cmdCode。
    common_cmd_codes = None

    for indicator_data in indicator_tables.values():
        cmd_codes = set(indicator_data)

        if common_cmd_codes is None:
            common_cmd_codes = cmd_codes
        else:
            common_cmd_codes &= cmd_codes

    return sorted(common_cmd_codes or set())


def write_detail_output(common_cmd_codes, indicator_tables):
    # 输出五张表横向合并后的明细表。
    fieldnames = ["cmdCode", *indicator_tables.keys()]

    with FIVE_TABLE_DETAIL_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()

        for cmd_code in common_cmd_codes:
            row = {"cmdCode": cmd_code}

            for indicator_name, indicator_data in indicator_tables.items():
                row[indicator_name] = format_decimal(indicator_data[cmd_code])

            writer.writerow(row)


def write_total_output(common_cmd_codes, indicator_tables):
    # 在共同 cmdCode 范围内，对五个指标分别求总额。
    with FIVE_TABLE_TOTAL_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["指标名称", "金额"])

        for indicator_name, indicator_data in indicator_tables.items():
            total_value = sum(
                (indicator_data[cmd_code] for cmd_code in common_cmd_codes),
                Decimal("0"),
            )
            writer.writerow([f"{indicator_name}_共同cmdCode总额", format_decimal(total_value)])


def write_check_output(common_cmd_codes, indicator_tables):
    # 输出检查表，方便确认每个输入表的 cmdCode 数量和最终交集数量。
    with FIVE_TABLE_CHECK_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["项目", "数量"])

        for indicator_name, indicator_data in indicator_tables.items():
            writer.writerow([f"{indicator_name}_原始cmdCode数量", len(indicator_data)])

        writer.writerow(["五个表共同cmdCode数量", len(common_cmd_codes)])


def main():
    # 主流程：读取五张汇总表，取共同 cmdCode，输出明细、总额和检查表。
    ensure_output_dirs()

    indicator_tables = {
        indicator_name: read_summary_table(csv_path)
        for indicator_name, csv_path in INPUT_TABLES.items()
    }
    common_cmd_codes = find_common_cmd_codes(indicator_tables)

    write_detail_output(common_cmd_codes, indicator_tables)
    write_total_output(common_cmd_codes, indicator_tables)
    write_check_output(common_cmd_codes, indicator_tables)

    print("参与整理的五张表:")
    for indicator_name, csv_path in INPUT_TABLES.items():
        print(f"- {indicator_name}: {csv_path}")

    print(f"五个表共同 cmdCode 数量: {len(common_cmd_codes)}")
    print(f"明细表: {FIVE_TABLE_DETAIL_FILE}")
    print(f"总额表: {FIVE_TABLE_TOTAL_FILE}")
    print(f"检查表: {FIVE_TABLE_CHECK_FILE}")


if __name__ == "__main__":
    main()
