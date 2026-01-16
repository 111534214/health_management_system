# ========================
# 匯入必要模組
# ========================

import os                          # 用來取得檔案路徑
from flask import Flask            # Flask 主程式
from datetime import timedelta     # 設定 Session 存活時間
from routes import main_bp, auth_bp  # 匯入藍圖（主頁、登入驗證）
import models                      # 資料庫模型與初始化


# ========================
# 1. 設定專案路徑
# ========================

# 取得目前檔案所在的資料夾路徑
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 指定 templates 資料夾路徑
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')

# 指定 static（CSS / JS / 圖片）資料夾路徑
STATIC_DIR = os.path.join(BASE_DIR, 'static')


# ========================
# 2. 初始化 Flask 應用程式
# ⚠️ 必須在註冊 Blueprint 之前
# ========================

app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,  # 自訂模板資料夾
    static_folder=STATIC_DIR       # 自訂靜態檔案資料夾
)


# ========================
# 3. Flask 基本設定
# ========================

# 設定 Flask Session 加密金鑰
# 優先使用系統環境變數 SECRET_KEY，若沒有則使用預設值
app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY',
    'default_secret_key_12345'
)

# 設定 Session 的存活時間（60 分鐘）
# 使用者在此時間內未操作，Session 會自動失效
app.permanent_session_lifetime = timedelta(minutes=60)


# ========================
# 4. 註冊 Blueprint（藍圖）
# ========================

# 註冊主功能藍圖（首頁、系統主要頁面）
app.register_blueprint(main_bp)

# 註冊登入驗證藍圖，並加上 /auth 前綴
# 例如：/auth/login、/auth/logout
app.register_blueprint(auth_bp, url_prefix='/auth')


# ========================
# 5. 啟動應用程式
# ========================

if __name__ == '__main__':

    # 初始化資料庫
    # 若資料表不存在會自動建立（包含你在 models.py 新增的欄位）
    models.init_db() 
    
    # 顯示系統啟動訊息
    print("🚀 專業健康管理系統已啟動：http://127.0.0.1:5000")
    
    # 啟動 Flask 伺服器
    # debug=True：程式修改後自動重啟（僅限開發環境）
    app.run(
        host='127.0.0.1',
        port=5000,
        debug=True
    )
