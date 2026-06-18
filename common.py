from decimal import Decimal, InvalidOperation
import csv


# 兼容不同文件里可能出现的 cmdCode 列名。
CMD_CODE_COLUMNS = ("queryCmdCode", "cmdCode", "CMD_CODE", "cmd_code", "cmdcode")

# 不参与后续计算的商品编码。
EXCLUDED_CMD_CODES = {"999999"}


def open_csv_with_fallback(csv_path):
    # 依次尝试常见编码，兼容 UTF-8、带 BOM 的 UTF-8 和中文系统常见编码。
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            file_obj = csv_path.open("r", encoding=encoding, newline="")
            file_obj.read(2048)
            file_obj.seek(0)
            return file_obj
        except UnicodeDecodeError:
            continue

    raise UnicodeDecodeError(
        "unknown",
        b"",
        0,
        1,
        f"无法识别文件编码: {csv_path}",
    )


def normalize_cmd_code(value, keep_excluded=False):
    # 把 HS 商品编码统一成 6 位字符串。
    # 例：10121 -> 010121，10121.0 -> 010121，010121 -> 010121。
    # 默认会把 EXCLUDED_CMD_CODES 里的编码当成空值，方便下游统一删除。
    cmd_code = str(value).strip()

    if not cmd_code:
        return ""

    if cmd_code.endswith(".0"):
        cmd_code = cmd_code[:-2]

    if cmd_code.isdigit() and len(cmd_code) in (5, 6):
        normalized_cmd_code = cmd_code.zfill(6)

        if normalized_cmd_code in EXCLUDED_CMD_CODES and not keep_excluded:
            return ""

        return normalized_cmd_code

    return ""


def is_excluded_cmd_code(value):
    # 判断是否是需要删除的商品编码。
    return normalize_cmd_code(value, keep_excluded=True) in EXCLUDED_CMD_CODES


def is_six_digit_cmd_code(value):
    # 判断是否能规范化为 6 位 HS 编码，并排除不参与计算的编码。
    cmd_code = normalize_cmd_code(value)
    return len(cmd_code) == 6 and cmd_code.isdigit()


def find_cmd_code_column(fieldnames):
    # 从 CSV 表头里找到 cmdCode 对应的真实列名。
    if not fieldnames:
        return None

    normalized_to_original = {
        fieldname.strip().lower(): fieldname
        for fieldname in fieldnames
    }

    for column in CMD_CODE_COLUMNS:
        matched_column = normalized_to_original.get(column.lower())
        if matched_column:
            return matched_column

    return None


def is_true_value(value):
    # 兼容 True、true、1、yes 等写法。
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def is_false_value(value):
    # 兼容 False、false、0、no 等写法。
    return str(value).strip().lower() in {"false", "0", "no", "n"}


def parse_decimal(value):
    # 使用 Decimal 汇总金额，避免浮点数累加误差。
    text = str(value).strip().replace(",", "")

    if not text:
        return Decimal("0")

    try:
        return Decimal(text)
    except InvalidOperation as error:
        raise ValueError(f"金额不是有效数字: {value!r}") from error


def format_decimal(value):
    # 输出金额时去掉无意义的小数尾巴。
    if value == value.to_integral_value():
        return str(value.quantize(Decimal("1")))

    return format(value.normalize(), "f")


def check_required_columns(fieldnames, required_columns, csv_path):
    # 检查 CSV 是否包含必须字段，缺列时直接停止。
    if not fieldnames:
        raise ValueError(f"{csv_path.name} 没有表头")

    missing_columns = [
        column
        for column in required_columns
        if column not in fieldnames
    ]

    if missing_columns:
        raise ValueError(f"{csv_path.name} 缺少这些列: {', '.join(missing_columns)}")


def read_cmd_code_set(csv_path):
    # 从 CSV 文件中读取 cmdCode，并统一补 0 后去重。
    if not csv_path.exists():
        raise FileNotFoundError(f"未找到文件: {csv_path}")

    with open_csv_with_fallback(csv_path) as csv_file:
        reader = csv.DictReader(csv_file)
        cmd_code_column = find_cmd_code_column(reader.fieldnames)

        if not cmd_code_column:
            raise ValueError(f"{csv_path.name} 中没有找到 cmdCode/queryCmdCode 列")

        return {
            normalize_cmd_code(row.get(cmd_code_column, ""))
            for row in reader
            if is_six_digit_cmd_code(row.get(cmd_code_column, ""))
        }


def read_summary_table(csv_path):
    # 读取 cmdCode 汇总表，返回 {cmdCode: primaryValue_sum}。
    if not csv_path.exists():
        raise FileNotFoundError(f"未找到文件: {csv_path}")

    result = {}

    with open_csv_with_fallback(csv_path) as csv_file:
        reader = csv.DictReader(csv_file)
        check_required_columns(reader.fieldnames, ["cmdCode", "primaryValue_sum"], csv_path)

        for row in reader:
            cmd_code = normalize_cmd_code(row.get("cmdCode", ""))

            if not cmd_code:
                continue

            result[cmd_code] = parse_decimal(row.get("primaryValue_sum", "0"))

    return result
