from decimal import Decimal, getcontext
import csv

from common import check_required_columns, format_decimal, normalize_cmd_code, open_csv_with_fallback, parse_decimal
from config import (
    FIVE_TABLE_DETAIL_FILE,
    FIVE_TABLE_TOTAL_FILE,
    INDICATOR_RESULT_FILE,
    ensure_output_dirs,
)


# 提高 Decimal 除法精度，避免指标计算时过早截断。
getcontext().prec = 28

# 明细表需要用到的金额列。
DETAIL_COLUMNS = [
    "cmdCode",
    "美国进口额",
    "中国进口额",
    "中国出口额",
    "世界进口额",
    "世界出口额",
]

# 总额表中的指标名称。
TOTAL_KEYS = {
    "美国进口总额": "美国进口额_共同cmdCode总额",
    "中国进口总额": "中国进口额_共同cmdCode总额",
    "中国出口总额": "中国出口额_共同cmdCode总额",
    "世界进口总额": "世界进口额_共同cmdCode总额",
    "世界出口总额": "世界出口额_共同cmdCode总额",
}


def safe_divide(numerator, denominator):
    # 安全除法：分母为 0 时返回 None，避免程序报错。
    if denominator == 0:
        return None

    return numerator / denominator


def format_optional_decimal(value):
    # 指标无法计算时输出空值；能计算时输出 Decimal 字符串。
    if value is None:
        return ""

    return format_decimal(value)


def read_total_values():
    # 读取共同 cmdCode 范围内的总额表。
    if not FIVE_TABLE_TOTAL_FILE.exists():
        raise FileNotFoundError(f"未找到总额表: {FIVE_TABLE_TOTAL_FILE}")

    total_rows = {}

    with open_csv_with_fallback(FIVE_TABLE_TOTAL_FILE) as total_file:
        reader = csv.DictReader(total_file)
        check_required_columns(reader.fieldnames, ["指标名称", "金额"], FIVE_TABLE_TOTAL_FILE)

        for row in reader:
            indicator_name = str(row.get("指标名称", "")).strip()
            total_rows[indicator_name] = parse_decimal(row.get("金额", "0"))

    total_values = {}
    for key, indicator_name in TOTAL_KEYS.items():
        if indicator_name not in total_rows:
            raise ValueError(f"{FIVE_TABLE_TOTAL_FILE.name} 中没有找到指标: {indicator_name}")

        total_values[key] = total_rows[indicator_name]

    return total_values


def calculate_rca(china_export, china_export_total, world_export, world_export_total):
    # RCA = (中国某编码出口额 / 中国总出口额) / (世界某编码出口额 / 世界总出口额)。
    china_export_share = safe_divide(china_export, china_export_total)
    world_export_share = safe_divide(world_export, world_export_total)

    if china_export_share is None or world_export_share in (None, Decimal("0")):
        return None

    return china_export_share / world_export_share


def calculate_tc(china_export, china_import):
    # TC = (中国某编码出口额 - 中国某编码进口额) / (中国某编码出口额 + 中国某编码进口额)。
    return safe_divide(china_export - china_import, china_export + china_import)


def calculate_tci(rca, us_import, us_import_total, world_import, world_import_total):
    # TCI = RCA * ((美国某编码进口额 / 美国总进口额) / (世界某编码进口额 / 世界总进口额))。
    us_import_share = safe_divide(us_import, us_import_total)
    world_import_share = safe_divide(world_import, world_import_total)

    if rca is None or us_import_share is None or world_import_share in (None, Decimal("0")):
        return None

    return rca * (us_import_share / world_import_share)


def calculate_indicators():
    # 逐行读取五表共同 cmdCode 明细表，计算 TC、RCA、TCI。
    if not FIVE_TABLE_DETAIL_FILE.exists():
        raise FileNotFoundError(f"未找到明细表: {FIVE_TABLE_DETAIL_FILE}")

    total_values = read_total_values()
    output_rows = []

    with open_csv_with_fallback(FIVE_TABLE_DETAIL_FILE) as detail_file:
        reader = csv.DictReader(detail_file)
        check_required_columns(reader.fieldnames, DETAIL_COLUMNS, FIVE_TABLE_DETAIL_FILE)

        for row in reader:
            cmd_code = normalize_cmd_code(row.get("cmdCode", ""))

            if not cmd_code:
                continue

            us_import = parse_decimal(row.get("美国进口额", "0"))
            china_import = parse_decimal(row.get("中国进口额", "0"))
            china_export = parse_decimal(row.get("中国出口额", "0"))
            world_import = parse_decimal(row.get("世界进口额", "0"))
            world_export = parse_decimal(row.get("世界出口额", "0"))

            rca = calculate_rca(
                china_export,
                total_values["中国出口总额"],
                world_export,
                total_values["世界出口总额"],
            )
            tc = calculate_tc(china_export, china_import)
            tci = calculate_tci(
                rca,
                us_import,
                total_values["美国进口总额"],
                world_import,
                total_values["世界进口总额"],
            )

            output_rows.append({
                "cmdCode": cmd_code,
                "中国出口额": format_decimal(china_export),
                "中国进口额": format_decimal(china_import),
                "世界出口额": format_decimal(world_export),
                "世界进口额": format_decimal(world_import),
                "美国进口额": format_decimal(us_import),
                "RCA": format_optional_decimal(rca),
                "TC": format_optional_decimal(tc),
                "TCI": format_optional_decimal(tci),
            })

    return output_rows


def write_output(output_rows):
    # 输出最终指标结果表。
    fieldnames = [
        "cmdCode",
        "中国出口额",
        "中国进口额",
        "世界出口额",
        "世界进口额",
        "美国进口额",
        "RCA",
        "TC",
        "TCI",
    ]

    with INDICATOR_RESULT_FILE.open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)


def main():
    # 主流程：读取明细表和总额表，计算 TC、RCA、TCI。
    ensure_output_dirs()
    output_rows = calculate_indicators()
    write_output(output_rows)

    print(f"指标结果文件: {INDICATOR_RESULT_FILE}")
    print(f"输出 cmdCode 数量: {len(output_rows)}")


if __name__ == "__main__":
    main()
