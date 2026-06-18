from pathlib import Path


# =========================
# 需要换年份时，优先只改这里
# =========================

# 统计年份。以后换成 2022、2024 等年份时，先改这个值。
YEAR = "2023"

# 中国和美国在数据中的国家代码。
CHINA_CODE = "156"
USA_CODE = "842"

# 代码文件夹。
CODE_DIR = Path(__file__).resolve().parent

# 数据文件所在目录。
# 当前这份可复用代码和原项目目录同级，所以先默认读取原项目目录。
# 如果以后把代码复制到别的地方，只需要改这里。
DATA_DIR = CODE_DIR.parent / "calculation of trade indicators"

# 输出目录。所有新结果默认写到这里，避免覆盖原项目已经算完的数据。
OUTPUT_DIR = CODE_DIR / "输出结果" / YEAR
WORLD_OUTPUT_DIR = OUTPUT_DIR / "world"


# =========================
# 原始输入文件
# =========================

# 中国 UNTD 原始数据文件。
CHINA_RAW_FILE = DATA_DIR / f"UNTD_DATA_{YEAR}.csv"

# 美国原始数据文件。
# 注意：这个文件名包含 202001-202312，是你当前项目里的原始文件名；
# 如果以后换别的年份或别的文件名，只改这里。
USA_RAW_FILE = DATA_DIR / "hs6位 美国对all 202001-202312 进出口.csv"


# =========================
# 中间输出和最终输出
# =========================

# 美国数据：清洗后明细和美国进口额汇总。
USA_CLEAN_FILE = OUTPUT_DIR / f"美国_{YEAR}_进口_清洗后.csv"
USA_IMPORT_SUMMARY_FILE = OUTPUT_DIR / f"美国_{YEAR}_进口_cmdCode汇总.csv"

# 中国数据：清洗后明细、中国进口额汇总、中国出口额汇总。
CHINA_CLEAN_FILE = OUTPUT_DIR / f"UNTD_DATA_{YEAR}_清洗后.csv"
CHINA_IMPORT_SUMMARY_FILE = OUTPUT_DIR / f"中国_{YEAR}_进口_cmdCode汇总.csv"
CHINA_EXPORT_SUMMARY_FILE = OUTPUT_DIR / f"中国_{YEAR}_出口_cmdCode汇总.csv"

# 用美国进口、中国进口、中国出口三个表取共同 cmdCode，供世界数据爬虫使用。
COMMON_CMD_CODE_FOR_CRAWLER_FILE = WORLD_OUTPUT_DIR / f"{YEAR}_待爬虫_共同cmdCode.csv"

# 世界数据爬虫原始输出。
WORLD_RAW_FILES = {
    "M": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_M.csv",
    "x": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_x.csv",
}

# 世界数据爬虫完成记录，用于中断后续跑。
WORLD_COMPLETED_FILES = {
    "M": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_M_完成cmdCode.csv",
    "x": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_x_完成cmdCode.csv",
}

# 世界数据清洗后输出。
WORLD_CLEAN_FILES = {
    "M": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_M_清洗后.csv",
    "x": WORLD_OUTPUT_DIR / f"世界数据_{YEAR}_flowCode_x_清洗后.csv",
}

# 世界数据按 cmdCode 聚合后的汇总表。
WORLD_SUMMARY_FILES = {
    "M": WORLD_OUTPUT_DIR / f"世界_{YEAR}_进口_cmdCode汇总.csv",
    "x": WORLD_OUTPUT_DIR / f"世界_{YEAR}_出口_cmdCode汇总.csv",
}

# 五个表共同 cmdCode 的明细表、总额表和检查表。
FIVE_TABLE_DETAIL_FILE = OUTPUT_DIR / f"{YEAR}_五个共同cmdCode指标明细表.csv"
FIVE_TABLE_TOTAL_FILE = OUTPUT_DIR / f"{YEAR}_五个共同cmdCode指标总额表.csv"
FIVE_TABLE_CHECK_FILE = OUTPUT_DIR / f"{YEAR}_五个共同cmdCode指标检查表.csv"

# TC、RCA、TCI 最终结果。
INDICATOR_RESULT_FILE = OUTPUT_DIR / f"{YEAR}_TC_RCA_TCI指标计算结果.csv"


# =========================
# Comtrade 网页接口配置
# =========================

# 网站表格每页 500 行。
PAGE_SIZE = 500

# 每次请求之间暂停秒数，降低接口压力。
REQUEST_INTERVAL_SECONDS = 0.5

# 每处理多少个 cmdCode 打印一次进度。
PROGRESS_INTERVAL = 50

# 请求头沿用你原项目的爬虫代码。
# 注意：X-CSRF-TOKEN 和 Cookie 可能会过期；如果请求失败，需要重新从网页获取后替换这里。
COMTRADE_HEADERS = {
    "Authorization": "",
    "X-CSRF-TOKEN": "CfDJ8NokmKYaha5DgCZP2tQ0vH1h6-ZZpeWFTPlOy34YaxeTQRol3OGjH8maz43N_g5QHd1Jm2DC9FjWIciuQrU2rGxD-Tof6z7A_og75hiObTELTgTMLdsesXyFm5ThVIWdLjAe5grkBPhyb6D9u_josnY",
    "Cookie": "_ga=GA1.1.1524167444.1781592035; .AspNetCore.Antiforgery.cdV5uW_Ejgc=CfDJ8NokmKYaha5DgCZP2tQ0vH2-x0FjpCYJoW0ZcVEHcYP8j2H7L6nQPNwLOY-jr9pM7c_LkaZJVS6t7KzOcG5MqbnTZ0YpBFrr1j-saSALcnkSpgFZ4E3i-Iq7NlLoGnx6bKdHknHx9PGzbnYxeVrDFAI; _ga_ZM6T0558N7=GS2.1.s1781673140$o2$g1$t1781674027$j60$l0$h0; _ga_4TQXCK3CPF=GS2.1.s1781673141$o2$g1$t1781674027$j60$l0$h0; _ga_TK9BQL5X7Z=GS2.1.s1781673141$o2$g1$t1781674027$j60$l0$h0; _ga_789698GL1L=GS2.1.s1781673141$o2$g1$t1781674027$j60$l0$h0",
    "User-Agent": "Apifox/1.0.0 (https://apifox.com)",
    "Content-Type": "application/json",
    "Accept": "*/*",
    "Host": "comtradeplus.un.org",
    "Connection": "keep-alive",
}


def ensure_output_dirs():
    # 创建输出目录。只创建目录，不会覆盖任何旧数据文件。
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    WORLD_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
