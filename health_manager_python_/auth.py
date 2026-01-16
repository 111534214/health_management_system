# 從 Flask 匯入 Blueprint（模組化路由）、頁面渲染、請求物件、重新導向、URL 組合、提示訊息、Session
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

# 匯入資料模型（目前尚未使用，之後可接資料庫）
import models 

# 建立一個名為 auth 的 Blueprint，負責「登入 / 登出」相關功能
auth_bp = Blueprint('auth', __name__)


# ========================
# 登入功能
# ========================
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():

    # 若 Session 中已存在 logged_in，代表使用者已登入
    # 直接導向首頁，避免重複登入
    if session.get('logged_in'):
        return redirect(url_for('main.index'))
        
    # 若使用者送出表單（POST）
    if request.method == 'POST':

        # 從表單中取得帳號與密碼
        username = request.form.get('username')
        password = request.form.get('password')

        # ========================
        # 模擬使用者資料庫（帳號 / 密碼 / 顯示名稱）
        # 實務上應從資料庫撈取
        # ========================
        user_db = {
            "demo": {
                "pw": "123456",
                "display_name": "用戶A"
            },
            "demo2": {
                "pw": "1234",
                "display_name": "用戶B"
            }
        }

        # ========================
        # 登入驗證邏輯
        # 1. 帳號存在
        # 2. 密碼正確
        # ========================
        if username in user_db and user_db[username]["pw"] == password:

            # 🚀 關鍵修正：
            # 在寫入新登入者資訊前，先清空 Session
            # 避免殘留上一次登入的使用者資料（例如顯示名稱錯誤）
            session.clear() 
            
            # 設定登入狀態
            session['logged_in'] = True

            # 儲存登入帳號
            session['username'] = username

            # 儲存使用者顯示名稱（例如：用戶A）
            session['display_name'] = user_db[username]["display_name"]
            
            # 從 Session 中安全取得顯示名稱
            display_name = session.get('display_name')

            # 顯示登入成功訊息
            flash(f'登入成功，歡迎 {display_name}！', 'success')

            # 登入成功後導向首頁
            return redirect(url_for('main.index'))

        else:
            # 帳號或密碼錯誤
            flash('用戶名或密碼錯誤。', 'danger')
    
    # GET 請求時，顯示登入頁面
    return render_template('login.html')


# ========================
# 登出功能
# ========================
@auth_bp.route('/logout')
def logout():

    # 🚀 關鍵修正：
    # 使用 session.clear() 一次清除所有 Session 資料
    # 包含 logged_in、username、display_name
    # 確保下次登入不會讀到舊使用者資料
    session.clear()

    # 顯示登出成功訊息
    flash('您已成功登出系統。', 'info')

    # 登出後導向登入頁
    return redirect(url_for('auth.login'))
