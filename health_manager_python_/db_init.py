# ========================
# 資料庫快速初始化輔助工具
# ========================
# 此腳本用來「快速建立（或確認）空的資料庫」
# 主要用途：
# 1. 第一次執行專案時建立 health.db
# 2. 確保資料庫存在，避免主程式啟動錯誤

import models    # 匯入資料庫初始化邏輯（init_db）
import os        # 用來檢查檔案是否存在、取得路徑


# 僅在直接執行此檔案時才會執行以下程式碼
# 若被其他檔案 import，則不會自動執行
if __name__ == '__main__':

    # 檢查目前資料夾中是否已存在 health.db
    if os.path.exists('health.db'):

        # 若資料庫已存在，顯示其完整路徑
        print('health.db already exists at', os.path.abspath('health.db'))

    else:
        # 若資料庫不存在，呼叫 models.init_db() 建立資料表
        models.init_db()

        # 顯示資料庫初始化完成訊息
        print('Initialized health.db in current folder')
