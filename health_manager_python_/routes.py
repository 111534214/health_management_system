
from flask import (
    Blueprint, render_template, request, redirect, 
    url_for, jsonify, flash, make_response, session
)
from datetime import datetime, timedelta
import io
import base64
import csv
import random
import smtplib
from email.mime.text import MIMEText

# 第三方套件
import requests
import math
from deep_translator import GoogleTranslator
from collections import Counter

# Matplotlib 繪圖設定
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.font_manager as fm

# 專案內部模組
import models
import utils
from models import get_records # 根據需求保留特定導入

from flask import Response
from urllib.parse import quote
from datetime import datetime



# 設定中文字體 (以 Windows 為例)
plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei'] 
plt.rcParams['axes.unicode_minus'] = False # 解決負號顯示問題


main_bp = Blueprint('main', __name__)
auth_bp = Blueprint('auth', __name__)

# --- 1. 設置中文字體與環境變數 ---
try:
    my_font = fm.FontProperties(fname=None, family='Microsoft YaHei')
except Exception as e:
    print(f"Warning: Failed to load Microsoft YaHei, using fallback. Error: {e}")
    my_font = fm.FontProperties(fname=None, family='SimHei') 

# --- 2. 輔助工具函數 ---

WEATHER_API_URL = "http://api.openweathermap.org/data/2.5/weather"

def get_weather_suggestion():
    import config 
    api_key = config.OPENWEATHER_API_KEY
    city = config.CITY_NAME
    if api_key == 'YOUR_OPENWEATHER_API_KEY' or not city:
        return "⚠️ 請在 config.py 中設定 API 金鑰以啟用天氣建議。", None
    params = {'q': city, 'appid': api_key, 'units': 'metric', 'lang': 'zh_tw'}
    try:
        response = requests.get(WEATHER_API_URL, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        temp = round(data['main']['temp'])
        weather_desc = data['weather'][0]['description']
        weather_main = data['weather'][0]['main']
        if 'Rain' in weather_main:
            suggestion = "🌧️ 今日有雨，建議在室內做瑜珈或肌力訓練喔！🧘"
        elif temp >= 30:
            suggestion = "🔥 氣溫偏高，請盡量在清晨或傍晚運動，並多喝水 💧"
        elif temp <= 15:
            suggestion = "❄️ 天氣較冷，戶外運動請注意保暖，別感冒了 🧣"
        else:
            suggestion = "🌳 天氣良好，非常適合去公園散步或慢跑！🏃"
        return f"位於 {city} 今日 {temp}°C {weather_desc}，{suggestion}", temp
    except:
        return "⚠️ 無法取得即時天氣資訊。", None

def calculate_bmi(weight, height):
    try:
        # 確保輸入不是 None 且不是空字串
        if weight is not None and height is not None:
            w = float(weight)
            h = float(height)
            
            if h > 0:
                height_m = h / 100.0
                # 計算 BMI 並四捨五入至小數點後 1 位 (醫學通常取 1 位)
                return round(w / (height_m ** 2), 1)
    except (ValueError, TypeError, ZeroDivisionError):
        # 捕捉轉換失敗、型別錯誤或除以零的情況
        return None
    return None

def get_bmi_status(bmi):
    if bmi is None: return "無資料"
    elif bmi < 18.5: return "體重過輕"
    elif bmi < 24: return "正常範圍"
    elif bmi < 27: return "體重過重"
    elif bmi < 30: return "輕度肥胖"
    elif bmi < 35: return "中度肥胖"
    else: return "重度肥胖"

def get_health_analysis(records):
    suggestions = []
    if not records:
        return ["歡迎開始紀錄！數據是改變的起點。"]
    latest = records[0] 
    bmi = calculate_bmi(latest.get('weight'), latest.get('height'))
    status = get_bmi_status(bmi)
    if bmi:
        suggestions.append(f"💪 **體態分析**：目前 BMI 為 **{bmi}** ({status})。")
    sleep = latest.get('sleep_hours')
    if sleep is not None and float(sleep) < 6:
        suggestions.append("😴 **睡眠提醒**：睡眠不足 6 小時，建議提早休息。")
    water = latest.get('water_ml')
    if water is not None and int(water) < 1500:
        suggestions.append("💧 **飲水提醒**：昨日飲水較少，請記得補充水分。")
    return suggestions

# --- 3. 藍圖與路由控制 ---

main_bp = Blueprint('main', __name__)


# [修正點] 這是唯一的首頁路由
@main_bp.route('/')
def index():
    # 1. 權限檢查：若沒登入，徹底導向登入頁
    if not session.get('logged_in'): 
        return redirect(url_for('auth.login'))
    
# 2. 獲取身分：徹底解決 A/B 混淆
    username = session.get('username')
    
    # 🚀 強制邏輯：如果帳號是 demo2，不管 Session 存什麼，一律強制轉為 用戶B
    if username == "demo2":
        current_profile = "用戶B"
    else:
        # 其他帳號才去抓 session 存的名字，都沒有就用 用戶A
        current_profile = session.get('active_profile_name') or session.get('display_name') or "用戶A"

    # 同步更新 Session，確保 analysis 頁面也能抓到正確的「用戶B」
    session['active_profile_name'] = current_profile
    session['display_name'] = current_profile

    # 3. 取得所有紀錄
    all_records = models.get_records()
    
    # 🚀 [關鍵修正]：資料隔離邏輯
    # 確保 records 只包含當前登入者的資料，絕對不混雜
    records = [r for r in all_records if str(r.get('name')).strip() == current_profile]
    
    # 4. 排序：最新日期在前
    records.sort(key=lambda x: x.get('date', '2000-01-01'), reverse=True)
    
    # 5. 獲取天氣與 AI 建議
    weather_suggestion, current_temp = get_weather_suggestion()
    health_suggestions = get_health_analysis(records)
    
    # 6. 進度計算與目標
    goal = models.get_goal(current_profile)
    progress = {'steps': 0, 'water': 0, 'weight_diff': 0} 
    today_str = datetime.now().strftime('%Y-%m-%d')
    is_today_recorded = False 
    
    if records:
        latest = records[0] 
        # 判斷最新的一筆是不是今天
        if latest.get('date') == today_str:
            is_today_recorded = True
            
            # 只有今天有紀錄，才計算當日的進度百分比
            if goal:
                if goal.get('steps_goal', 0) > 0:
                    progress['steps'] = min(int((latest.get('steps') or 0) / goal['steps_goal'] * 100), 100)
                if goal.get('water_goal', 0) > 0:
                    progress['water'] = min(int((latest.get('water_ml') or 0) / goal['water_goal'] * 100), 100)
        
        # 體重差距通常是跟「最新紀錄」比，不一定要是今天，所以放在判斷式外面
        if goal and latest.get('weight') and goal.get('weight_goal'):
            progress['weight_diff'] = round(float(latest['weight']) - float(goal['weight_goal']), 1)

    # 📊 準備七日趨勢圖 (僅限該用戶)
    last_seven_records = records[:7][::-1]
    chart_labels = [datetime.strptime(r['date'], '%Y-%m-%d').strftime('%m/%d') if '-' in str(r.get('date')) else r.get('date', '') for r in last_seven_records]
    chart_steps = [r.get('steps') or 0 for r in last_seven_records]
    chart_water = [r.get('water_ml') or 0 for r in last_seven_records]

    # 7. 🚀 [關鍵修正]：身分清單不要顯示所有人的名字
    # 既然你已經取消了切換功能，available_profiles 應該只包含「自己」
    # 這樣前端下拉選單就不會出現別人的名字，防止演示時出包
    available_profiles = [current_profile]

    daily_quote = get_motivational_quote()

    return render_template('dashboard.html', 
                           current_profile_name=current_profile,
                           available_profiles=available_profiles,
                           weather_suggestion=weather_suggestion,
                           health_suggestions=health_suggestions,
                           goal=goal,
                           progress=progress,
                           is_today_recorded=is_today_recorded,
                           daily_quote=daily_quote,
                           chart_labels=chart_labels,   
                           chart_steps=chart_steps,      
                           chart_water=chart_water)



# 新增設定目標的路由
@main_bp.route('/update_goals', methods=['POST'])
def update_goals():
    current_user = session.get('active_profile_name', '用戶A')
    weight = request.form.get('weight_goal')
    steps = request.form.get('steps_goal')
    water = request.form.get('water_goal')
    models.set_goal(current_user, weight, steps, water)
    flash("目標設定成功！", "success")
    return redirect(url_for('main.index'))


@main_bp.route('/switch_profile', methods=['POST'])
def switch_profile():
    new_profile = request.form.get('profile_name')
    if new_profile:
        # 🚀 修正：不要動 username (帳號)，只動身分 (Profile)
        session['active_profile_name'] = new_profile
        
        # 同時為了確保歷史紀錄能抓到對的人，我們統一使用這個變數
        flash(f'已切換至身分：{new_profile}', 'info')
    
    return redirect(url_for('main.index'))

def safe_cast(val, to_type, default=0):
    """
    防呆小工具：嘗試轉換型別，失敗則回傳預設值，避免程式噴錯。
    """
    try:
        if val is None or str(val).strip() == "":
            return default
        return to_type(val)
    except (ValueError, TypeError):
        return default


@main_bp.route('/add_data', methods=['GET', 'POST'])
def add_data():
    if 'logged_in' not in session: 
        return redirect(url_for('auth.login'))

    current_user = session.get('display_name')

    if request.method == 'POST':
        # --- 防呆第一步：使用安全轉型 ---
        f = lambda key, default=0.0: safe_cast(request.form.get(key), float, default)
        i = lambda key, default=0: safe_cast(request.form.get(key), int, default)

        weight = f('weight', 0.0)
        height = f('height', 175.0)
        
        # --- 防呆第二步：檢查關鍵數據是否合理 (邏輯防呆) ---
        if weight <= 0:
            flash('錯誤：體重必須大於 0！', 'danger')
            return render_template('add_data.html', today_date=request.form.get('date'), current_user=current_user)

        # BMR 智慧判斷
        input_bmr = request.form.get('bmr')
        if not input_bmr or input_bmr.strip() == "":
            bmr = round((10 * weight) + (6.25 * height) - (5 * 25) + 5, 1)
        else:
            bmr = safe_cast(input_bmr, float, 0.0)

        # 整合資料
        new_record = {
            'name': current_user,  
            'date': request.form.get('date') or datetime.now().strftime('%Y-%m-%d'),
            'weight': weight,
            'height': height,
            'bmi': f('bmi'),
            'body_fat': f('body_fat'),
            # ... 其他欄位以此類推 ...
            'sys_bp': i('sys_bp'),
            'dia_bp': i('dia_bp'),
            'bmr': bmr,
            'mood': request.form.get('mood', '普通'),
            'notes': request.form.get('notes', '')
        }

        try:
            models.add_record(new_record)
            flash(f'數據儲存成功！BMR 估算為: {bmr}', 'success')
        except Exception as e:
            flash(f'寫入資料庫失敗：{str(e)}', 'danger')
            
        return redirect(url_for('main.index'))

    today_date = datetime.now().strftime('%Y-%m-%d')
    return render_template('add_data.html', today_date=today_date, current_user=current_user)


@main_bp.route('/add_record', methods=['POST'])
def add_record():
    # 1. 確保用戶已選擇身份
    profile_name = session.get('profile_name', '預設用戶')

    # 2. 收集表單數據 (包含原本欄位與新的 InBody 欄位)
    data = {
        'name': profile_name,
        'date': request.form.get('date'),
        'weight': request.form.get('weight'),
        'height': request.form.get('height'),
        'body_fat': request.form.get('body_fat'),
        'sleep_hours': request.form.get('sleep_hours'),
        'water_ml': request.form.get('water_ml'),
        'steps': request.form.get('steps'),
        'calories': request.form.get('calories'),
        'mood': request.form.get('mood'),
        'notes': request.form.get('notes'),
        
        # 🚀 關鍵新增：對接 InBody 數據
        'muscle_mass': request.form.get('muscle_mass'),
        'bone_mass': request.form.get('bone_mass'),
        'visceral_fat': request.form.get('visceral_fat'),
        'body_water': request.form.get('body_water'),
        'bmr': request.form.get('bmr')
    }

    # 3. 呼叫 models.py 中我們剛改好的 add_record 函數
    try:
        models.add_record(data)
        flash("✅ 成功紀錄今日數據（包含專業體成份指標）！", "success")
    except Exception as e:
        flash(f"❌ 儲存失敗：{str(e)}", "danger")

    return redirect(url_for('main.index'))


@main_bp.route('/history')
def history():
    # 1. 權限檢查
    if 'logged_in' not in session: 
        return redirect(url_for('auth.login'))
    
    # 2. 獲取身分 (確保與 Session 鍵名一致)
    current_profile = session.get('display_name')
    if not current_profile:
        username = session.get('username')
        current_profile = "用戶B" if username == "demo2" else "用戶A"

    # 3. 獲取前端傳來的查詢參數 (來自搜尋表單)
    search_query = request.args.get('q', '')      # 關鍵字
    start_date = request.args.get('start', '')    # 開始日期
    end_date = request.args.get('end', '')        # 結束日期

    # 4. 直接呼叫 models 中寫好的過濾函數 (在資料庫層級篩選)
    records = models.get_filtered_records(
        current_profile, 
        search_query=search_query, 
        start_date=start_date, 
        end_date=end_date
    )
    
    # 5. [優化] BMI 計算與格式化 (如果資料庫沒存 BMI，這裡動態算)
    for r in records:
        if r.get('weight') and r.get('height'):
            # BMI = kg / m^2
            h_meter = r['height'] / 100
            r['display_bmi'] = round(r['weight'] / (h_meter ** 2), 1)
        else:
            r['display_bmi'] = r.get('bmi', '--') # 若有存就用存的，否則顯示 --

    # 6. 回傳資料到模板，記得把搜尋參數傳回去，讓搜尋框能保留文字
    return render_template('history.html', 
                           records=records, 
                           current_profile=current_profile,
                           search_query=search_query,
                           start_date=start_date,
                           end_date=end_date)
@main_bp.route('/edit_record/<int:record_id>', methods=['GET', 'POST'])
def edit_record(record_id):
    # --- 🔒 安全檢查：確保已登入 ---
    if 'logged_in' not in session:
        return redirect(url_for('auth.login'))

    # 1. 先抓取該筆紀錄的原始資料
    record = models.get_record_by_id(record_id)
    
    # 🚀 身份同步邏輯
    username = session.get('username')
    current_profile = session.get('active_profile_name')
    if username == "demo2" and (not current_profile or current_profile == "用戶A"):
        current_profile = "用戶B"
        session['active_profile_name'] = "用戶B"
    elif not current_profile:
        current_profile = "用戶A"

    # --- 🔒 安全檢查：防止跨身分編輯 ---
    if not record:
        flash("找不到該筆紀錄。", "danger")
        return redirect(url_for('main.history'))
    
    if str(record.get('name')).strip() != current_profile:
        flash(f"權限不足：無法修改他人紀錄。", "danger")
        return redirect(url_for('main.history'))

    # --- 2. 處理 POST 提交修改 ---
    if request.method == 'POST':
        # 🎯 使用安全轉換工具 (防呆型別轉換)
        # f: 轉浮點數, i: 轉整數
        f = lambda key, default=0.0: safe_cast(request.form.get(key), float, default)
        i = lambda key, default=0: safe_cast(request.form.get(key), int, default)

        # 🚀 關鍵修正：補齊所有與資料庫/歷史紀錄對齊的欄位
        updated_data = {
            'name': current_profile, 
            'date': request.form.get('date', '').strip(),
            'weight': f('weight'),
            'height': f('height', 175.0), # 預設身高防呆
            'bmi': f('bmi'),
            'body_fat': f('body_fat'),
            'muscle_mass': f('muscle_mass'),
            'smm': f('smm'),
            'ffm': f('ffm'),
            'smi': f('smi'),
            'protein': f('protein'),
            'visceral_fat': f('visceral_fat'), # 部分 InBody 為小數，建議用 float
            'bmr': f('bmr'),
            'body_age': f('body_age'),
            'ecw_ratio': f('ecw_ratio'),
            'bone_mass': f('bone_mass'),
            'sys_bp': i('sys_bp'), # 收縮壓
            'dia_bp': i('dia_bp'), # 舒張壓
            'body_water': f('body_water'),
            'steps': i('steps'),
            'water_ml': i('water_ml'),
            'sleep_hours': f('sleep_hours'),
            'mood': request.form.get('mood', '普通'),
            'notes': request.form.get('notes', '').strip()
        }
        
        # 🚀 自動補算 BMI (如果前端沒算好)
        if updated_data['weight'] > 0 and updated_data['height'] > 0:
            h_meter = updated_data['height'] / 100
            updated_data['bmi'] = round(updated_data['weight'] / (h_meter ** 2), 1)

        # 3. 呼叫邏輯層驗證 (確認所有欄位是否已填寫)
        # 提醒：請確保 utils.validate_record 內的判斷邏輯也包含這些欄位
        ok, msg = utils.validate_record(updated_data)
        if not ok:
            flash(f"修改失敗: {msg}", 'danger')
            return render_template('edit.html', record=record, error_message=msg)
            
        # 4. 執行資料庫更新
        models.update_record(record_id, updated_data)
        flash("✅ 紀錄修改成功！", 'success')
        return redirect(url_for('main.history'))
    
    # --- 5. 處理 GET 請求 ---
    return render_template('edit.html', record=record)

@main_bp.route('/delete_record/<int:record_id>', methods=['POST'])
def delete_record(record_id):
    models.delete_record(record_id)
    flash("紀錄已刪除。", 'success')
    return redirect(url_for('main.history'))


@main_bp.route('/analysis')
def analysis():
    if 'logged_in' not in session: 
        return redirect(url_for('auth.login'))
    
    # --- 💡 關鍵修正：身分判定邏輯優化 ---
    login_username = session.get('username')
    active_profile = session.get('active_profile_name')

    # 如果是 demo2 登入，且身分被設為 用戶A (或是空的)，強制修正為 用戶B
    if login_username == 'demo2':
        if not active_profile or active_profile == '用戶A':
            active_profile = '用戶B'
            session['active_profile_name'] = '用戶B' # 同步修正 Session 防止下次出錯
    
    # 最終決定的查詢名稱
    current_user = active_profile or login_username

    # 🚀 強制除錯印出：請看 Terminal 黑色視窗
    print(f"--- 偵測到登入帳號: {login_username} ---")
    print(f"--- 最終查詢身分: {current_user} ---")

    # 3. 從資料庫抓取該用戶的紀錄
    records = models.get_filtered_records(current_user, sort_order="ASC")
    
    print(f"--- 資料庫回傳筆數: {len(records)} 筆 ---")

    # 2. 沒資料時的防護
    if not records:
        flash(f"親愛的 {current_user}，目前尚無資料可供分析。", "warning")
        return redirect(url_for('main.index'))

    # --- 數據處理工具 ---
    def to_float(val):
        try: 
            return float(val) if val is not None and str(val).strip() != '' else None
        except: 
            return None

    # 整理圖表需要的 X 軸 (日期)
    dates = [r['date'] for r in records]
    
    # --- 提取各項生理數據 ---
    bmis = [round(r['weight'] / ((r['height']/100)**2), 1) if r.get('weight') and r.get('height') else None for r in records]
    mood_list = [r.get('mood') for r in records if r.get('mood')]
    sys_bps = [to_float(r.get('sys_bp')) for r in records]
    dia_bps = [to_float(r.get('dia_bp')) for r in records]
    calories_intake = [to_float(r.get('calories')) for r in records]
    steps = [to_float(r.get('steps')) for r in records]
    water = [to_float(r.get('water_ml')) for r in records]
    muscle_mass = [to_float(r.get('muscle_mass')) for r in records]
    body_fat = [to_float(r.get('body_fat')) for r in records]
    visceral_fat = [to_float(r.get('visceral_fat')) for r in records]

    # --- 智慧建議邏輯 ---
    latest = records[-1] 
    latest_bf = to_float(latest.get('body_fat'))
    latest_mm = to_float(latest.get('muscle_mass'))
    advice = get_exercise_advice(latest_bf, latest_mm)
    
    # YouTube 推薦關鍵字
    search_keyword = "居家健身" 
    if latest_bf:
        if latest_bf > 28: search_keyword = "超慢跑 入門"
        elif latest_bf > 25: search_keyword = "HIIT 燃脂運動"
    elif latest_mm and latest_mm < 45:
        search_keyword = "居家 增肌訓練"

    videos = get_youtube_videos(search_keyword)
    
    # 熱量缺口
    caloric_gap = 0
    l_cal = to_float(latest.get('calories'))
    l_bmr = to_float(latest.get('bmr'))
    if l_cal and l_bmr:
        caloric_gap = int(l_cal - l_bmr)

    # --- 打包圖表數據 ---
    charts_data = {
        'bmi_chart': create_line_chart(dates, bmis, 'BMI 趨勢', 'BMI', color='#9b59b6'),
        'mood_chart': create_pie_chart(mood_list, '心情佔比'),
        'steps_chart': create_line_chart(dates, steps, '每日步數趨勢', '步數', color='#10b981'),
        'water_chart': create_bar_chart(dates, water, '飲水紀錄', 'ml'),
        'bp_chart': create_bp_chart(dates, sys_bps, dia_bps, '血壓波動趨勢'),
        'cal_chart': create_line_chart(dates, calories_intake, '每日攝取熱量', 'kcal', color='#f59e0b'),
        'composition_chart': create_combined_chart(dates, muscle_mass, body_fat),
        'visceral_fat_chart': create_line_chart(dates, visceral_fat, '內臟脂肪等級', '等級', color='#f97316')
    }
    
    return render_template('analysis.html', 
                           charts_data=charts_data, 
                           current_profile_name=current_user,
                           advice=advice,
                           videos=videos,
                           caloric_gap=caloric_gap)




@main_bp.route('/import_csv', methods=['POST'])
def import_csv():
    if 'file' not in request.files:
        flash('未選擇檔案', 'danger')
        return redirect(url_for('main.add_data'))
    
    file = request.files['file']
    if file and file.filename.endswith('.csv'):
        try:
            # 讀取檔案內容
            file_content = file.read().decode('utf-8')
            stream = io.StringIO(file_content)
            csv_reader = csv.DictReader(stream)
            
            success_count = 0
            # 將 bmi 加入 target_fields 確保它能被存入
            target_fields = [
                'name', 'date', 'sleep_hours', 'water_ml', 'steps', 
                'mood', 'weight', 'height', 'bmi', 'calories', 'body_fat', 
                'sys_bp', 'dia_bp', 'muscle_mass', 'smm', 'ffm', 
                'smi', 'protein', 'bone_mass', 'visceral_fat', 
                'body_water', 'ecw_ratio', 'bmr', 'body_age', 'notes'
            ]

            for row in csv_reader:
                if not row.get('name'): continue
                
                # 1. 抓取欄位並處理資料
                data = {k: row[k].strip() for k in row if k in target_fields}
                
                # 🚀 2. 核心修正：自動補全 BMI 邏輯
                # 如果 CSV 裡沒有 bmi，或是 bmi 是空值，就立刻計算
                if not data.get('bmi') or data.get('bmi') == '':
                    weight = data.get('weight')
                    height = data.get('height')
                    # 呼叫你剛才寫好的計算函數
                    computed_bmi = calculate_bmi(weight, height)
                    if computed_bmi:
                        data['bmi'] = str(computed_bmi) # 轉成字串存入字典

                # 3. 檢查這行資料是否通過驗證
                ok, msg = utils.validate_record(data)
                if ok:
                    models.add_record(data)
                    success_count += 1
                else:
                    print(f"跳過不合法資料: {msg}, 資料內容: {data}")

            flash(f"成功匯入 {success_count} 筆紀錄！", 'success')
        except Exception as e:
            print(f"匯入錯誤詳情: {e}")
            flash(f"匯入失敗: {e}", 'danger')
            
    return redirect(url_for('main.history'))


from urllib.parse import quote  # 記得在檔案最上方 import
import io
import csv
from flask import make_response, session, redirect, url_for, flash

@main_bp.route('/export_csv')
def export_csv():
    # 1. 取得目前登入的顯示名稱
    current_user = session.get('display_name', '用戶A')
    
    # 2. 撈取並篩選資料
    all_records = models.get_records()
    records = [r for r in all_records if str(r.get('name')) == current_user]
    
    if not records:
        flash('目前沒有您的健康紀錄可供匯出。', 'info')
        return redirect(url_for('main.index'))

    # 3. 準備 CSV 內容 (一定要在 make_response 之前！)
    output = io.StringIO()
    output.write('\ufeff')  # 加上 BOM 防止 Excel 亂碼
    
    fieldnames = [
        'name', 'date', 'weight', 'height', 'bmi', 'body_fat', 
        'muscle_mass', 'smm', 'ffm', 'smi', 'protein', 'bone_mass', 
        'visceral_fat', 'bmr', 'body_age', 'body_water', 'ecw_ratio', 
        'sys_bp', 'dia_bp', 'sleep_hours', 'water_ml', 'steps', 
        'calories', 'mood', 'notes'
    ]
    
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for r in records:
        writer.writerow({k: r.get(k, '') for k in fieldnames})
    
    # 4. 建立回應 (這時候才讀取 output.getvalue())
    response = make_response(output.getvalue())
    
    # 5. 處理中文檔名編碼
    filename = f"health_data_{current_user}.csv"
    encoded_filename = quote(filename) 
    
    response.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"
    response.headers["Content-type"] = "text/csv; charset=utf-8-sig"
    
    return response

# --- 4. 圖表輔助函數 ---
def plot_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def create_line_chart(x, y, title, ylabel, color='#007bff'):
    """
    建立標準單軸折線圖，具備自動日期抽樣功能。
    """
    fig, ax = plt.subplots(figsize=(10, 5)) 
    
    # 過濾 None 值以防繪圖崩潰
    valid_data = [(xi, yi) for xi, yi in zip(x, y) if yi is not None]
    if not valid_data:
        plt.close(fig)
        return None
    x_val, y_val = zip(*valid_data)

    ax.plot(x_val, y_val, marker='o', color=color, linewidth=2)
    
    ax.set_title(title, fontproperties=my_font, fontsize=14)
    ax.set_ylabel(ylabel, fontproperties=my_font, fontsize=12)

    # 🚀 自動過濾日期標籤：當紀錄多達數十筆時，自動只顯示約 10 個標籤
    ax.xaxis.set_major_locator(ticker.MaxNLocator(nbins=10)) 

    # 旋轉與右對齊優化
    plt.xticks(rotation=45, ha='right', fontproperties=my_font, fontsize=10)

    plt.tight_layout()
    
    result = plot_to_base64(fig)
    plt.close(fig) 
    return result

def create_bar_chart(x, y, title, ylabel):
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(x, y, color='#28a745')
    ax.set_title(title, fontproperties=my_font)
    plt.xticks(rotation=45)
    plt.tight_layout()
    return plot_to_base64(fig)

def create_pie_chart(data_list, title):
    # 如果完全沒數據，回傳 None
    if not data_list:
        return None
    
    counts = Counter(data_list)
    fig, ax = plt.subplots(figsize=(6, 6))
    
    # 畫圓餅圖
    ax.pie(counts.values(), labels=counts.keys(), autopct='%1.1f%%', 
           startangle=140, textprops={'fontproperties': my_font})
    
    ax.set_title(title, fontproperties=my_font, fontsize=14)
    plt.tight_layout()
    
    result = plot_to_base64(fig)
    plt.close(fig)
    return result

def create_bp_chart(dates, sys_list, dia_list, title):
    fig, ax = plt.subplots(figsize=(10, 5))
    
    # 過濾 None 值的數據點
    valid_data = [(d, s, dd) for d, s, dd in zip(dates, sys_list, dia_list) if s is not None and dd is not None]
    if not valid_data:
        return None
        
    v_dates, v_sys, v_dia = zip(*valid_data)
    
    ax.plot(v_dates, v_sys, marker='o', color='#e74c3c', label='收縮壓 (High)', linewidth=2)
    ax.plot(v_dates, v_dia, marker='o', color='#3498db', label='舒張壓 (Low)', linewidth=2)
    
    # 繪製正常血壓背景區域 (80-120 mmHg)
    ax.axhspan(80, 120, color='green', alpha=0.1, label='正常範圍')
    
    ax.set_title(title, fontproperties=my_font, fontsize=14)
    ax.set_ylabel('mmHg', fontproperties=my_font)
    ax.legend(prop=my_font)
    plt.xticks(rotation=45)
    plt.tight_layout()
    return plot_to_base64(fig)



# --- 修正後的 Login 路由 ---
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        selected_profile = request.form.get('active_profile', '用戶A')

        if password == "1234": 
            session.permanent = True
            session['logged_in'] = True
            session['username'] = username
            session['active_profile_name'] = selected_profile
            
            # 🔥 [關鍵新增] 登入後自動執行檢查與發信
            try:
                check_and_send_reminder(selected_profile)
            except Exception as e:
                print(f"背景檢查提醒失敗: {e}") # 不要讓發信失敗導致登入卡住

            flash(f"歡迎回來，{selected_profile}！", "success")
            return redirect(url_for('main.index'))
        else:
            flash("密碼錯誤，請重試。", "danger")
            
    return render_template('login.html')

# 必須使用 @auth_bp，且函數名稱必須是 logout
@auth_bp.route('/logout')
def logout():
    session.clear()
    flash("您已成功登出。", "info")
    return redirect(url_for('auth.login'))

def get_advanced_ai_advice(record):
    suggestions = []
    
    # 1. 基礎代謝率 (BMR) 與熱量攝取分析
    if record.get('calories') and record.get('bmr'):
        cal = int(record['calories'])
        bmr = int(record['bmr'])
        if cal < bmr:
            suggestions.append(
                "⚠️ <strong style='color: #dc3545;'>熱量攝取過低</strong>：今日攝取低於基礎代謝率 (BMR)，長期可能導致代謝下降與肌肉流失。"
            )
        elif cal > bmr + 500:
            suggestions.append(
                "ℹ️ <strong>熱量盈餘</strong>：攝取熱量高於 BMR 較多，若無高強度訓練，需注意體脂肪堆積。"
            )

    # 2. 內臟脂肪指數分析
    if record.get('visceral_fat'):
        v_fat = int(record['visceral_fat'])
        if v_fat >= 15:
            suggestions.append(
                "🚨 <strong style='color: #dc3545;'>內臟脂肪警戒</strong>：指數達 15 以上屬高風險，強烈建議減少含糖飲食並諮詢醫師。"
            )
        elif v_fat >= 10:
            suggestions.append(
                "⚠️ <strong>內臟脂肪偏高</strong>：指數大於 10，建議增加每週 150 分鐘的有氧運動以降低心血管風險。"
            )

    # 3. 肌肉量與蛋白質建議
    if record.get('muscle_mass') and record.get('weight'):
        muscle_ratio = (float(record['muscle_mass']) / float(record['weight'])) * 100
        if muscle_ratio < 30:  # 假設一個簡易比例
            suggestions.append(
                "💪 <strong>肌力強化建議</strong>：肌肉佔比較低，建議提高蛋白質攝取並加入阻力訓練。"
            )

    return suggestions

def generate_analysis_charts():
    # 1. 獲取資料
    all_records = get_records() # 獲取該使用者的紀錄
    # 依照日期排序（由舊到新）以便繪圖
    sorted_records = sorted(all_records, key=lambda x: x['date'])
    
    dates = [r['date'] for r in sorted_records][-7:] # 取最近 7 筆
    muscle_mass = [r.get('muscle_mass') for r in sorted_records][-7:]
    body_fat = [r.get('body_fat') for r in sorted_records][-7:]
    visceral_fat = [r.get('visceral_fat') for r in sorted_records][-7:]

    charts_data = {}

    # --- 範例：繪製「體組成黃金交叉圖」(肌肉 vs 體脂) ---
    if any(muscle_mass) and any(body_fat):
        fig, ax1 = plt.subplots(figsize=(6, 4))
        
        # 左軸：肌肉量
        ax1.set_xlabel('日期')
        ax1.set_ylabel('肌肉量 (kg)', color='tab:green')
        ax1.plot(dates, muscle_mass, color='tab:green', marker='o', label='肌肉量')
        ax1.tick_params(axis='y', labelcolor='tab:green')

        # 右軸：體脂率
        ax2 = ax1.twinx()
        ax2.set_ylabel('體脂率 (%)', color='tab:red')
        ax2.plot(dates, body_fat, color='tab:red', marker='s', label='體脂率')
        ax2.tick_params(axis='y', labelcolor='tab:red')

        plt.title('增肌減脂趨勢圖')
        
        # 轉為 Base64
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight')
        charts_data['composition_chart'] = base64.b64encode(buf.getvalue()).decode('utf-8')
        plt.close()

    # --- 範例：繪製「內臟脂肪趨勢」 ---
    if any(visceral_fat):
        plt.figure(figsize=(6, 4))
        plt.plot(dates, visceral_fat, color='#f97316', marker='D', linewidth=2)
        plt.axhline(y=10, color='r', linestyle='--', alpha=0.5) # 危險警戒線
        plt.title('內臟脂肪水平變化')
        plt.ylabel('等級')
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight')
        charts_data['visceral_fat_chart'] = base64.b64encode(buf.getvalue()).decode('utf-8')
        plt.close()

    return charts_data


def create_composition_chart(dates, muscle, fat, title):
    # 過濾無效數據
    valid_data = [(d, m, f) for d, m, f in zip(dates, muscle, fat) if m is not None and f is not None]
    if not valid_data: return None
    
    v_dates, v_muscle, v_fat = zip(*valid_data)

    plt.figure(figsize=(8, 5))
    fig, ax1 = plt.subplots()

    # 左軸：肌肉量 (綠色)
    ax1.set_xlabel('日期')
    ax1.set_ylabel('肌肉量 (kg)', color='#10b981')
    ax1.plot(v_dates, v_muscle, color='#10b981', marker='o', linewidth=2, label='肌肉量')
    ax1.tick_params(axis='y', labelcolor='#10b981')

    # 右軸：體脂率 (紅色)
    ax2 = ax1.twinx()
    ax2.set_ylabel('體脂率 (%)', color='#ef4444')
    ax2.plot(v_dates, v_fat, color='#ef4444', marker='s', linewidth=2, label='體脂率')
    ax2.tick_params(axis='y', labelcolor='#ef4444')

    plt.title(title)
    fig.tight_layout()
    
    # 轉為 Base64 (延用你現有的邏輯)
    img = io.BytesIO()
    plt.savefig(img, format='png', bbox_inches='tight')
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode()
    plt.close()
    return plot_url

def get_exercise_advice(body_fat, muscle_mass):
    """根據 InBody 數據給予精確的運動處方"""
    if body_fat is None:
        return "💡 系統需要體脂率數據來為您規劃專屬課程。"

    # 1. 高體脂、低肌肉 (泡芙人型)
    if body_fat > 28 and (muscle_mass is None or muscle_mass < 45):
        return """
        🎯 <b>目標：全身燃脂與基礎代謝提升</b><br>
        🏃 <b>建議運動：</b> 快走、超慢跑、橢圓機 (每日 40 分鐘)。<br>
        💪 <b>肌力訓練：</b> 徒手深蹲、撐地爬行、跪姿伏地挺身 (每週 3 次)。<br>
        📝 <b>小叮嚀：</b> 先以有氧減脂為主，保護膝蓋，減少跳躍動作。
        """

    # 2. 高體脂、高肌肉 (壯碩型)
    elif body_fat > 25:
        return """
        🎯 <b>目標：高效率燃脂與線條顯現</b><br>
        🔥 <b>建議運動：</b> HIIT 高強度間歇訓練、波比跳、波浪繩 (每組 30 秒，休息 30 秒)。<br>
        💪 <b>肌力訓練：</b> 保持大重量訓練 (硬舉、臥推) 以維持代謝。<br>
        📝 <b>小叮嚀：</b> 建議加入早晨空腹有氧 20 分鐘，能有效突破體脂平台期。
        """

    # 3. 正常體脂、低肌肉 (消瘦型)
    elif muscle_mass and muscle_mass < 50:
        return """
        🎯 <b>目標：增肌與結構強化</b><br>
        🏋️ <b>建議運動：</b> 專注重量訓練，減少長距離有氧以防止肌肉損耗。<br>
        💪 <b>肌力訓練：</b> 漸進式超負荷訓練 (深蹲、引體向上、啞鈴推舉)。<br>
        🥩 <b>飲食建議：</b> 運動後 30 分鐘內補充高品質蛋白質與碳水。<br>
        📝 <b>小叮嚀：</b> 睡眠需達 7-8 小時，肌肉是在休息時生長的。
        """

    # 4. 體態優良 (標準型/運動員型)
    else:
        return """
        🎯 <b>目標：維持體能與專項強化</b><br>
        🤺 <b>建議運動：</b> 攀岩、游泳、專項球類運動，增加身體靈活度。<br>
        💪 <b>肌力訓練：</b> 加入核心訓練 (棒式變體、藥球訓練)。<br>
        📝 <b>小叮嚀：</b> 嘗試週期化訓練，避免身體產生適應性。
        """
    
def create_combined_chart(dates, muscle, fat):
    """
    建立肌肉與體脂雙 Y 軸對比圖，適用於觀察增肌減脂趨勢。
    """
    # 建立畫布
    fig, ax1 = plt.subplots(figsize=(10, 5))
    
    # 過濾掉雙方都有 None 的情況，確保繪圖點對齊
    valid_data = [(d, m, f) for d, m, f in zip(dates, muscle, fat) if m is not None and f is not None]
    if not valid_data:
        plt.close(fig)
        return None
    
    v_dates, v_muscle, v_fat = zip(*valid_data)

    # 🚀 解決日期標籤過多導致重疊的問題
    ax1.xaxis.set_major_locator(ticker.MaxNLocator(nbins=8))
    plt.xticks(rotation=45, ha='right', fontproperties=my_font)

    # 第一軸：肌肉量 (左邊，綠色)
    color_muscle = '#10b981'
    ax1.set_ylabel('肌肉量 (kg)', color=color_muscle, fontproperties=my_font)
    ax1.plot(v_dates, v_muscle, color=color_muscle, marker='o', linewidth=3, label='肌肉量')
    ax1.tick_params(axis='y', labelcolor=color_muscle)

    # 第二軸：體脂率 (右邊，紅色)
    ax2 = ax1.twinx()
    color_fat = '#ef4444'
    ax2.set_ylabel('體脂率 (%)', color=color_fat, fontproperties=my_font)
    ax2.plot(v_dates, v_fat, color=color_fat, marker='s', linewidth=3, label='體脂率')
    ax2.tick_params(axis='y', labelcolor=color_fat)

    plt.title('增肌減脂：肌肉與體脂對照趨勢', fontproperties=my_font, fontsize=14)
    fig.tight_layout()
    
    # 轉成 base64 格式
    result = plot_to_base64(fig)
    plt.close(fig)
    return result



# --- 郵件提醒輔助函數 ---
def check_and_send_reminder(profile_name):
    # --- 1. 追蹤點：有沒有進入函數 ---
    print(f"\n--- 正在檢查 {profile_name} 的紀錄狀態 ---")
    
    all_records = models.get_records()
    user_records = [r for r in all_records if r.get('name') == profile_name]
    
    if not user_records:
        print("❌ 檢查結果：此用戶完全沒有歷史紀錄，跳過發信。")
        return 
    
    # 取得最新日期
    latest_date_str = max([r['date'] for r in user_records])
    latest_date = datetime.strptime(latest_date_str, '%Y-%m-%d')
    days_diff = (datetime.now() - latest_date).days
    
    # --- 2. 追蹤點：計算出來的天數是多少 ---
    print(f"📅 最後紀錄日期：{latest_date_str}")
    print(f"⏳ 距離今天已過天數：{days_diff} 天")

    # 🚀 關鍵測試：將 days=3 暫時改為 days=-1
    if days_diff > 3: 
        print("💡 符合發信條件，開始嘗試連線 Gmail SMTP...")
        
        target_email = "111534214@stu.ukn.edu.tw" 
        GMAIL_USER = 'healthmanagerpython@gmail.com'
        GMAIL_APP_PASSWORD = 'ijpc rxrz hzco amfq' 
        
        # 你的原本發信邏輯
        content = f"嘿 {profile_name}！\n\n發現您自 {latest_date_str} 以來就沒有更新體態數據了。規律紀錄是達成目標的第一步，快回系統看看吧！"
        msg = MIMEText(content, 'plain', 'utf-8')
        msg['Subject'] = '📢 體態紀錄提醒'
        msg['From'] = GMAIL_USER
        msg['To'] = target_email

        try:
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
                server.send_message(msg)
            print(f"✅ 提醒信已成功發送至 {target_email}")
        except Exception as e:
            print(f"❌ 郵件發送失敗，原因：{e}")
    else:
        print("⏭️ 未達發信門檻（未超過 3 天），所以沒發信。")

def get_youtube_videos(exercise_keyword):
    # API 設定
    API_KEY = "AIzaSyBKG-7rFznoaqHtlRBVBD2_L6dYia6tKX4"
    search_url = "https://www.googleapis.com/youtube/v3/search"
    
    # 🚀 定義一些隨機修飾詞，讓「換一批」按鈕點下去有變化
    modifiers = ["最新", "熱門", "專業", "快速燃脂", "新手推薦", "每日必做", "完整版"]
    random_mod = random.choice(modifiers)
    
    # 建立內部的抓取邏輯
    def fetch_data(query):
        # 將關鍵字加上隨機修飾詞
        final_query = f"{query} {random_mod} 居家健身 教學"
        
        params = {
            'part': 'snippet',
            'q': final_query,
            'maxResults': 2,
            'type': 'video',
            'key': API_KEY,
            'videoEmbeddable': 'true'
        }
        try:
            r = requests.get(search_url, params=params, timeout=5)
            r.raise_for_status()
            return r.json().get('items', [])
        except Exception as e:
            print(f"⚠️ 抓取 '{final_query}' 失敗: {e}")
            return []

    # 1. 嘗試使用當前的運動建議關鍵字搜尋
    items = fetch_data(exercise_keyword)
    
    # 2. 如果沒抓到影片（例如建議字太奇怪），改用通用的熱門關鍵字
    if not items:
        print(f"🔍 找不到特定影片，自動切換至備案關鍵字...")
        # 備案也加上隨機性，確保一定有影片看
        items = fetch_data("居家運動燃脂")

    # 3. 整理回傳格式給前端 HTML
    videos = []
    for item in items:
        videos.append({
            'video_id': item['id']['videoId'],
            'title': item['snippet']['title'],
            'thumbnail': item['snippet']['thumbnails']['high']['url']
        })
    return videos

def get_motivational_quote():
    url = "https://zenquotes.io/api/random"
    try:
        response = requests.get(url, timeout=3)
        if response.status_code == 200:
            data = response.json()
            english_text = data[0]['q']
            author = data[0]['a']
            
            # 🚀 進行翻譯
            chinese_text = GoogleTranslator(source='en', target='zh-TW').translate(english_text)
            
            return {
                'en': english_text,
                'zh': chinese_text,
                'author': author
            }
    except Exception as e:
        print(f"翻譯或抓取失敗: {e}")
    
    # 備案語錄 (格式一致)
    fallbacks = [
        {"en": "Action is the foundational key to all success.", "zh": "行動是成功的基石。", "author": "Pablo Picasso"},
        {"en": "Health is wealth.", "zh": "健康即是財富。", "author": "Proverb"}
    ]
    return random.choice(fallbacks)


def get_nutrition_info(chinese_query):
    APP_ID = "c8f91468"
    APP_KEY = "92a73885d05e3075d99b97175df0b72c"
    url = "https://api.edamam.com/api/nutrition-data"
    
    try:
        # 1. 翻譯
        english_query = GoogleTranslator(source='zh-TW', target='en').translate(chinese_query)
        
        params = {
            'app_id': APP_ID,
            'app_key': APP_KEY,
            'ingr': english_query
        }
        
        response = requests.get(url, params=params, timeout=5)
        data = response.json()

        # 🚀 2. 核心修正：從 ingredients 的第一項中提取數據
        # 根據你的日誌，數據存在於 data['ingredients'][0]['parsed'][0]['nutrients']
        if 'ingredients' in data and len(data['ingredients']) > 0:
            parsed_data = data['ingredients'][0]['parsed'][0]
            nutrients = parsed_data['nutrients']
            
            return {
                'original': chinese_query,
                'translated': english_query,
                'calories': round(nutrients.get('ENERC_KCAL', {}).get('quantity', 0)),
                'protein': round(nutrients.get('PROCNT', {}).get('quantity', 0), 1),
                'fat': round(nutrients.get('FAT', {}).get('quantity', 0), 1),
                'carbs': round(nutrients.get('CHOCDF', {}).get('quantity', 0), 1)
            }
            
        # 備案：如果外層直接有 calories (有時 API 會直接給總計)
        elif data.get('calories') is not None:
            return {
                'original': chinese_query,
                'translated': english_query,
                'calories': round(data.get('calories')),
                'protein': round(data.get('totalNutrients', {}).get('PROCNT', {}).get('quantity', 0), 1),
                'fat': round(data.get('totalNutrients', {}).get('FAT', {}).get('quantity', 0), 1),
                'carbs': round(data.get('totalNutrients', {}).get('CHOCDF', {}).get('quantity', 0), 1)
            }
            
    except Exception as e:
        print(f"❌ 解析失敗，錯誤詳情: {str(e)}")
    
    return None


@main_bp.route('/get_nutrition')  # 🚀 注意：這裡要跟隨你的 Blueprint 名稱
def get_nutrition():
    query = request.args.get('query')
    if not query:
        return jsonify({"error": "No query provided"}), 400
        
    # 呼叫我們先前整合了翻譯與 Edamam 的函數
    info = get_nutrition_info(query) 
    
    if info:
        return jsonify(info)
    else:
        return jsonify({"error": "Could not fetch nutrition data"}), 500
