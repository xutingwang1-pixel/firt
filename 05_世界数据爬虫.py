from time import sleep
from urllib.parse import urlencode
import csv
import http.client
import json

from common import find_cmd_code_column, is_excluded_cmd_code, is_six_digit_cmd_code, normalize_cmd_code
from config import (
    COMMON_CMD_CODE_FOR_CRAWLER_FILE,
    COMTRADE_HEADERS,
    PAGE_SIZE,
    PROGRESS_INTERVAL,
    REQUEST_INTERVAL_SECONDS,
    WORLD_COMPLETED_FILES,
    WORLD_RAW_FILES,
    YEAR,
    ensure_output_dirs,
)


# 输出 CSV 中固定放在最前面的查询信息字段。
BASE_OUTPUT_FIELDS = ["queryCmdCode", "queryTradeFlow", "queryPageStart", "queryPageSize"]

# 先抓出口 x，再抓进口 M，和你原来的世界爬虫顺序保持一致。
TRADE_FLOWS = ("x", "M")


def read_cmd_codes():
    # 读取待爬虫共同 cmdCode，并统一为 6 位字符串。
    if not COMMON_CMD_CODE_FOR_CRAWLER_FILE.exists():
        raise FileNotFoundError(f"未找到待爬虫 cmdCode 文件: {COMMON_CMD_CODE_FOR_CRAWLER_FILE}")

    with COMMON_CMD_CODE_FOR_CRAWLER_FILE.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        cmd_code_column = find_cmd_code_column(reader.fieldnames)

        if not cmd_code_column:
            raise ValueError(f"{COMMON_CMD_CODE_FOR_CRAWLER_FILE.name} 中没有找到 cmdCode 列")

        return sorted({
            normalize_cmd_code(row.get(cmd_code_column, ""))
            for row in reader
            if is_six_digit_cmd_code(row.get(cmd_code_column, ""))
        })


def build_request_params(cmd_code, trade_flow, start, length, draw):
    # 每个 cmdCode、贸易流向和分页位置都会生成一套请求参数。
    return {
        "draw": str(draw),
        "start": str(start),
        "length": str(length),
        "selectedProductOptionsModified": "C",
        "selectedFrequencyOptionsModified": "A",
        "selectedClassificationOptionsModified": "HS",
        "selectValuePeriodsModified": YEAR,
        "selectValueReportersModified": "all",
        "selectValueincludeDescModified": "True",
        "selectValuecountOnlyModified": "False",
        "selectValuePartnersModified": "all",
        "selectValueTradeflowsModified": trade_flow,
        "selectValueCommodityCodesModified": cmd_code,
        "selectValueCustomsCodesModified": "c00",
        "selectValueTransportCodesModified": "0",
        "selectValueSecondPartnersModified": "0",
        "selectValueAggregateByModified": "none",
        "selectValueBreakdownModeModified": "classic",
    }


def fetch_comtrade_data(cmd_code, trade_flow, start, length, draw):
    # 请求 Comtrade 网页接口，并返回解析后的 JSON。
    params = build_request_params(cmd_code, trade_flow, start, length, draw)
    payload = json.dumps({**params, "userID": None})
    path = f"/api/Trade/getDataComtrade?{urlencode(params)}"

    conn = http.client.HTTPSConnection("comtradeplus.un.org", timeout=60)
    try:
        conn.request("POST", path, payload, COMTRADE_HEADERS)
        response = conn.getresponse()
        response_text = response.read().decode("utf-8", "replace")
    finally:
        conn.close()

    if response.status < 200 or response.status >= 300:
        raise RuntimeError(
            f"请求失败: cmdCode={cmd_code}, tradeFlow={trade_flow}, start={start}, "
            f"status={response.status}, body={response_text[:500]}"
        )

    try:
        return json.loads(response_text)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"接口返回不是有效 JSON: cmdCode={cmd_code}, tradeFlow={trade_flow}, start={start}, "
            f"body={response_text[:500]}"
        ) from error


def find_records(data):
    # 从接口返回 JSON 中递归寻找“列表形式的数据行”。
    if isinstance(data, list):
        if all(isinstance(item, dict) for item in data):
            return data

        for item in data:
            records = find_records(item)
            if records:
                return records

    if isinstance(data, dict):
        for key in ("data", "Data", "items", "results", "Records", "records", "dataset"):
            if key in data:
                records = find_records(data[key])
                if records:
                    return records

        for value in data.values():
            records = find_records(value)
            if records:
                return records

    return []


def find_total_count(data):
    # 尝试从返回 JSON 中找到总行数，用于判断分页何时结束。
    if not isinstance(data, dict):
        return None

    for key in ("recordsTotal", "recordsFiltered", "totalRecords", "total", "count"):
        value = data.get(key)

        if isinstance(value, int):
            return value

        if isinstance(value, str) and value.isdigit():
            return int(value)

    for value in data.values():
        total_count = find_total_count(value)
        if total_count is not None:
            return total_count

    return None


def build_page_signature(records):
    # 用每页首行、末行和行数做签名，防止分页参数无效时重复写同一页。
    if not records:
        return "empty"

    signature_data = {
        "count": len(records),
        "first": records[0],
        "last": records[-1],
    }
    return json.dumps(signature_data, sort_keys=True, ensure_ascii=False)


def flatten_record(record, prefix=""):
    # 将嵌套字典展开为 CSV 适合保存的一层字段。
    flattened = {}

    for key, value in record.items():
        field_name = f"{prefix}.{key}" if prefix else str(key)

        if isinstance(value, dict):
            flattened.update(flatten_record(value, field_name))
        elif isinstance(value, list):
            flattened[field_name] = json.dumps(value, ensure_ascii=False)
        elif value is None:
            flattened[field_name] = ""
        else:
            flattened[field_name] = value

    return flattened


def read_existing_fieldnames(output_path):
    # 如果输出文件已经存在，读取已有表头，便于续写。
    if not output_path.exists() or output_path.stat().st_size == 0:
        return None

    with output_path.open("r", encoding="utf-8-sig", newline="") as output_file:
        reader = csv.reader(output_file)
        return next(reader, None)


def build_fieldnames(existing_fieldnames, records):
    # 根据已有表头和本次返回数据，得到完整表头。
    fieldnames = list(existing_fieldnames or BASE_OUTPUT_FIELDS)
    seen_fields = set(fieldnames)

    for record in records:
        for field in record:
            if field not in seen_fields:
                fieldnames.append(field)
                seen_fields.add(field)

    return fieldnames


def rewrite_csv_with_new_header(output_path, old_fieldnames, new_fieldnames):
    # 如果后续页面出现新字段，就扩展表头并原子替换原文件。
    temp_path = output_path.with_suffix(output_path.suffix + ".tmp")

    with output_path.open("r", encoding="utf-8-sig", newline="") as source_file, temp_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as temp_file:
        reader = csv.DictReader(source_file, fieldnames=old_fieldnames)
        writer = csv.DictWriter(temp_file, fieldnames=new_fieldnames, extrasaction="ignore")
        writer.writeheader()
        next(reader, None)

        for row in reader:
            writer.writerow(row)

    temp_path.replace(output_path)


def append_records(output_path, records):
    # 每一页请求成功后立即追加写入 CSV，避免中途停止导致前面结果丢失。
    if not records:
        return 0

    existing_fieldnames = read_existing_fieldnames(output_path)
    fieldnames = build_fieldnames(existing_fieldnames, records)

    if existing_fieldnames is None:
        file_mode = "w"
        should_write_header = True
    else:
        file_mode = "a"
        should_write_header = False

        if fieldnames != existing_fieldnames:
            rewrite_csv_with_new_header(output_path, existing_fieldnames, fieldnames)

    with output_path.open(file_mode, encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames, extrasaction="ignore")

        if should_write_header:
            writer.writeheader()

        writer.writerows(records)

    return len(records)


def read_completed_cmd_codes(completed_path):
    # 读取已经完整抓取完成的 cmdCode。
    if not completed_path.exists() or completed_path.stat().st_size == 0:
        return set()

    with completed_path.open("r", encoding="utf-8-sig", newline="") as completed_file:
        reader = csv.DictReader(completed_file)
        cmd_code_column = find_cmd_code_column(reader.fieldnames)

        if not cmd_code_column:
            return set()

        return {
            normalize_cmd_code(row.get(cmd_code_column, ""))
            for row in reader
            if is_six_digit_cmd_code(row.get(cmd_code_column, ""))
        }


def append_completed_cmd_code(completed_path, cmd_code):
    # 一个 cmdCode 的所有分页都抓完后，再写入完成记录。
    file_exists = completed_path.exists() and completed_path.stat().st_size > 0

    with completed_path.open("a", encoding="utf-8-sig", newline="") as completed_file:
        writer = csv.writer(completed_file)

        if not file_exists:
            writer.writerow(["cmdCode"])

        writer.writerow([cmd_code])


def read_output_cmd_codes(output_path):
    # 读取输出文件里已经存在数据的 cmdCode，用于清理中断留下的半截数据。
    if not output_path.exists() or output_path.stat().st_size == 0:
        return set()

    with output_path.open("r", encoding="utf-8-sig", newline="") as output_file:
        reader = csv.DictReader(output_file)

        if not reader.fieldnames or "queryCmdCode" not in reader.fieldnames:
            return set()

        return {
            normalize_cmd_code(row.get("queryCmdCode", ""))
            for row in reader
            if is_six_digit_cmd_code(row.get("queryCmdCode", ""))
        }


def remove_cmd_code_rows(output_path, cmd_code):
    # 如果上次在某个 cmdCode 中途停止，先删除它的半截旧数据，再重新抓。
    if not output_path.exists() or output_path.stat().st_size == 0:
        return

    temp_path = output_path.with_suffix(output_path.suffix + ".tmp")

    with output_path.open("r", encoding="utf-8-sig", newline="") as source_file:
        reader = csv.DictReader(source_file)
        fieldnames = reader.fieldnames or BASE_OUTPUT_FIELDS

        with temp_path.open("w", encoding="utf-8-sig", newline="") as temp_file:
            writer = csv.DictWriter(temp_file, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()

            for row in reader:
                if normalize_cmd_code(row.get("queryCmdCode", "")) == cmd_code:
                    continue

                writer.writerow(row)

    temp_path.replace(output_path)


def fetch_and_write_all_pages(cmd_code, trade_flow, output_path):
    # 对单个 cmdCode 抓取所有分页，并边抓边写。
    start = 0
    draw = 1
    total_written_rows = 0
    seen_page_signatures = set()

    while True:
        response_data = fetch_comtrade_data(cmd_code, trade_flow, start, PAGE_SIZE, draw)
        records = find_records(response_data)
        total_count = find_total_count(response_data)

        if not records:
            print(f"[{trade_flow}] 请求成功: cmdCode={cmd_code}, start={start}, 返回 0 行")
            break

        page_signature = build_page_signature(records)
        if page_signature in seen_page_signatures:
            raise RuntimeError(
                f"检测到重复分页: cmdCode={cmd_code}, tradeFlow={trade_flow}, start={start}。"
                "这通常说明接口分页参数没有生效，需要检查网站第二页请求参数。"
            )
        seen_page_signatures.add(page_signature)

        flattened_records = []
        for record in records:
            flattened_record = flatten_record(record)
            flattened_record["queryCmdCode"] = cmd_code
            flattened_record["queryTradeFlow"] = trade_flow
            flattened_record["queryPageStart"] = start
            flattened_record["queryPageSize"] = PAGE_SIZE

            # 如果接口返回 cmdCode，也统一规范成 6 位字符串，并跳过排除编码。
            if "cmdCode" in flattened_record:
                if is_excluded_cmd_code(flattened_record["cmdCode"]):
                    continue

                normalized_record_cmd_code = normalize_cmd_code(flattened_record["cmdCode"])
                if normalized_record_cmd_code:
                    flattened_record["cmdCode"] = normalized_record_cmd_code

            flattened_records.append(flattened_record)

        written_rows = append_records(output_path, flattened_records)
        total_written_rows += written_rows

        total_text = "未知" if total_count is None else str(total_count)
        print(
            f"[{trade_flow}] 请求成功: cmdCode={cmd_code}, start={start}, "
            f"返回 {len(records)} 行, 累计写入 {total_written_rows} 行, 总数={total_text}"
        )

        if total_count is not None and start + len(records) >= total_count:
            break

        if len(records) < PAGE_SIZE:
            break

        start += PAGE_SIZE
        draw += 1
        sleep(REQUEST_INTERVAL_SECONDS)

    return total_written_rows


def crawl_one_trade_flow(cmd_codes, trade_flow, output_path, completed_path):
    # 对某个贸易流向循环所有 cmdCode。
    failed_requests = []
    total_written_rows = 0
    completed_cmd_codes = read_completed_cmd_codes(completed_path)
    existing_output_cmd_codes = read_output_cmd_codes(output_path)

    for index, cmd_code in enumerate(cmd_codes, start=1):
        if cmd_code in completed_cmd_codes:
            print(f"[{trade_flow}] 已完整抓取，跳过 {index}/{len(cmd_codes)}: cmdCode={cmd_code}")
            continue

        if cmd_code in existing_output_cmd_codes:
            print(f"[{trade_flow}] 删除上次中断留下的半截数据: cmdCode={cmd_code}")
            remove_cmd_code_rows(output_path, cmd_code)
            existing_output_cmd_codes.remove(cmd_code)

        print(f"[{trade_flow}] 开始请求 {index}/{len(cmd_codes)}: cmdCode={cmd_code}")

        try:
            written_rows = fetch_and_write_all_pages(cmd_code, trade_flow, output_path)
        except Exception as error:
            failed_requests.append((cmd_code, str(error)))
            print(f"[{trade_flow}] 请求失败: cmdCode={cmd_code}, error={error}")
            continue

        append_completed_cmd_code(completed_path, cmd_code)
        total_written_rows += written_rows
        print(f"[{trade_flow}] cmdCode={cmd_code} 完成，写入 {written_rows} 行")

        if index % PROGRESS_INTERVAL == 0 or index == len(cmd_codes):
            print(
                f"[{trade_flow}] 进度: {index}/{len(cmd_codes)}, "
                f"本次运行已写入 {total_written_rows} 行, 失败 {len(failed_requests)} 个"
            )

        sleep(REQUEST_INTERVAL_SECONDS)

    print(f"[{trade_flow}] 输出文件: {output_path}")
    print(f"[{trade_flow}] 完成记录文件: {completed_path}")
    print(f"[{trade_flow}] 本次运行写入数据行数: {total_written_rows}")
    print(f"[{trade_flow}] 请求失败数量: {len(failed_requests)}")

    if failed_requests:
        print(f"[{trade_flow}] 失败的 cmdCode:")
        for cmd_code, error in failed_requests:
            print(f"- {cmd_code}: {error}")


def main():
    # 主流程：读取共同 cmdCode，按 x、M 两个贸易流向爬取世界数据。
    ensure_output_dirs()
    cmd_codes = read_cmd_codes()
    print(f"读取到 {len(cmd_codes)} 个待爬虫 cmdCode")

    for trade_flow in TRADE_FLOWS:
        crawl_one_trade_flow(
            cmd_codes,
            trade_flow,
            WORLD_RAW_FILES[trade_flow],
            WORLD_COMPLETED_FILES[trade_flow],
        )


if __name__ == "__main__":
    main()
