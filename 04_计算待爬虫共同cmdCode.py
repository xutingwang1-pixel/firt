import csv

from common import read_cmd_code_set
from config import (
    CHINA_EXPORT_SUMMARY_FILE,
    CHINA_IMPORT_SUMMARY_FILE,
    COMMON_CMD_CODE_FOR_CRAWLER_FILE,
    USA_IMPORT_SUMMARY_FILE,
    ensure_output_dirs,
)


# 只用这三个已经汇总好的表取交集，得到后续世界数据爬虫需要查询的 cmdCode。
INPUT_TABLES = {
    "美国进口额": USA_IMPORT_SUMMARY_FILE,
    "中国进口额": CHINA_IMPORT_SUMMARY_FILE,
    "中国出口额": CHINA_EXPORT_SUMMARY_FILE,
}


def write_common_cmd_codes(common_cmd_codes):
    # 输出共同 cmdCode，保持 6 位字符串格式。
    with COMMON_CMD_CODE_FOR_CRAWLER_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["cmdCode"])

        for cmd_code in sorted(common_cmd_codes):
            writer.writerow([cmd_code])


def main():
    # 主流程：读取三张汇总表，取共同 cmdCode。
    ensure_output_dirs()

    cmd_code_sets = {}
    common_cmd_codes = None

    for table_name, table_path in INPUT_TABLES.items():
        cmd_codes = read_cmd_code_set(table_path)
        cmd_code_sets[table_name] = cmd_codes

        if common_cmd_codes is None:
            common_cmd_codes = set(cmd_codes)
        else:
            common_cmd_codes &= cmd_codes

    common_cmd_codes = common_cmd_codes or set()
    write_common_cmd_codes(common_cmd_codes)

    print("参与计算待爬虫 cmdCode 的文件:")
    for table_name, cmd_codes in cmd_code_sets.items():
        print(f"- {table_name}: {len(cmd_codes)} 个不重复 cmdCode")

    print(f"三张表共同 cmdCode 数量: {len(common_cmd_codes)}")
    print(f"输出文件: {COMMON_CMD_CODE_FOR_CRAWLER_FILE}")


if __name__ == "__main__":
    main()
