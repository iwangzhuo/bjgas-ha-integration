"""北京燃气集成常量定义."""

DOMAIN = "bjgas"
MANUFACTURER = "Beijing Gas"

# 配置项
CONF_TOKEN = "token"
CONF_USER_CODE = "user_code"
CONF_SCAN_INTERVAL = "scan_interval"

# API
BASE_URL = "https://zt.bjgas.com/bjgas-server"
API_QUERY_USER_INFO = "/i/api/intelligent/queryUserInfo"
API_GET_WEEK = "/i/api/intelligent/getWeekQry"
API_GET_YEAR = "/i/api/intelligent/getYearQry"
API_STEP_PRICE = "/r/api?sysName=CCB&apiName=CM-MOB-IF07"

DEFAULT_SCAN_INTERVAL = 3600  # 秒

# 默认请求头
BASE_HEADERS = {
    "X-Requested-With": "com.bjgas.shop",
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 10; Pixel Build/QP1A.191005.007.A3; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
        "Chrome/158.0.8127.46 Mobile Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

# 传感器 key
SENSOR_BALANCE = "balance"
SENSOR_MONTH_USAGE = "month_usage"
SENSOR_MONTH_COST = "month_cost"
SENSOR_YEAR_USAGE = "year_usage"
SENSOR_WEEK_USAGE = "week_usage"
SENSOR_GAS_PRICE = "gas_price"
SENSOR_VALVE_STATUS = "valve_status"
SENSOR_BATTERY = "battery"
SENSOR_UPDATE_DATE = "update_date"

# 近七天每日用量传感器前缀(day_1 表示最近第 1 天,即昨天)
SENSOR_DAY_PREFIX = "day_"
DAY_SENSOR_COUNT = 7

# 近十二个月用量传感器前缀(month_1 表示最近第 1 个月,即上月)
SENSOR_MONTH_PREFIX = "month_"
MONTH_SENSOR_COUNT = 12
