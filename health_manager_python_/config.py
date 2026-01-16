import os

# ========================
# 專案與資料庫路徑設定
# ========================

# 取得目前檔案所在的資料夾路徑
BASE_DIR = os.path.dirname(__file__)

# 設定 SQLite 資料庫檔案位置
# health.db 會建立在專案根目錄底下
DB_PATH = os.path.join(BASE_DIR, 'health.db')


# ========================
# 天氣 API（OpenWeather）設定
# ========================

# OpenWeather API 金鑰
# ⚠️ 正式專案建議改用環境變數，不要直接寫在程式碼中
OPENWEATHER_API_KEY = '2965d10756b6fcd98266fde79e3de351'

# 查詢的城市名稱（需使用英文）
# 例如：Taipei、Tokyo、Seoul
CITY_NAME = 'Taipei'
