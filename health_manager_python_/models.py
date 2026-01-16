import sqlite3, config
from datetime import datetime
import os

# ========================
# 資料庫連線相關
# ========================

def get_conn():
    # 建立 SQLite 資料庫連線
    # check_same_thread=False：允許 Flask 多執行緒使用
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    
    # 讓查詢結果可以用 dict 方式存取欄位
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    # 初始化資料庫與資料表
    conn = get_conn()
    c = conn.cursor()
    
    # 建立健康紀錄資料表（records）
    c.execute('''
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            date TEXT NOT NULL,
            sleep_hours REAL,
            water_ml INTEGER,
            steps INTEGER,
            mood TEXT,
            weight REAL,
            height REAL,
            calories INTEGER,   
            body_fat REAL,      
            sys_bp INTEGER,     
            dia_bp INTEGER,     
            muscle_mass REAL,    
            smm REAL,           
            ffm REAL,           
            smi REAL,           
            protein REAL,       
            bone_mass REAL,      
            visceral_fat INTEGER, 
            body_water REAL,     
            ecw_ratio REAL,    
            bmr INTEGER,
            body_age INTEGER,   
            notes TEXT,
            created_at TEXT NOT NULL
        )
    ''')
    
    # 建立使用者帳號資料表
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            email TEXT
        )
    ''')

    # 建立使用者目標資料表
    c.execute('''
        CREATE TABLE IF NOT EXISTS goals (
            name TEXT PRIMARY KEY,
            weight_goal REAL,
            steps_goal INTEGER,
            water_goal INTEGER,
            updated_at TEXT
        )
    ''')
    
    conn.commit()
    conn.close()


# ========================
# 目標（Goals）相關
# ========================

def set_goal(name, weight, steps, water):
    # 新增或更新使用者目標
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO goals (name, weight_goal, steps_goal, water_goal, updated_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        name, 
        _safe_float(weight), 
        _safe_int(steps), 
        _safe_int(water), 
        datetime.utcnow().isoformat()
    ))
    conn.commit()
    conn.close()


def get_goal(name):
    # 取得指定使用者的目標資料
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM goals WHERE name = ?', (name,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


# ========================
# 健康紀錄（Records）相關
# ========================

def add_record(data):
    # 新增一筆健康紀錄
    conn = get_conn()
    c = conn.cursor()
    
    # 新增資料（欄位數量需與 VALUES 一致）
    sql = '''
        INSERT INTO records (
            name, date, sleep_hours, water_ml, steps, mood, 
            weight, height, calories, body_fat, sys_bp, dia_bp,
            muscle_mass, smm, ffm, smi, protein, bone_mass, 
            visceral_fat, body_water, ecw_ratio, bmr, body_age,
            notes, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    '''
    params = (
        data.get('name'), 
        data.get('date'), 
        _safe_float(data.get('sleep_hours')), 
        _safe_int(data.get('water_ml')), 
        _safe_int(data.get('steps')), 
        data.get('mood'), 
        _safe_float(data.get('weight')),
        _safe_float(data.get('height')),
        _safe_int(data.get('calories')), 
        _safe_float(data.get('body_fat')), 
        _safe_int(data.get('sys_bp')),    
        _safe_int(data.get('dia_bp')),
        _safe_float(data.get('muscle_mass')),
        _safe_float(data.get('smm')),
        _safe_float(data.get('ffm')),
        _safe_float(data.get('smi')),
        _safe_float(data.get('protein')),
        _safe_float(data.get('bone_mass')),
        _safe_int(data.get('visceral_fat')),
        _safe_float(data.get('body_water')),
        _safe_float(data.get('ecw_ratio')),
        _safe_int(data.get('bmr')),    
        _safe_int(data.get('body_age')),
        data.get('notes'), 
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )
    c.execute(sql, params)
    conn.commit()
    conn.close()


def get_filtered_records(name, search_query=None, start_date=None, end_date=None, sort_order="DESC"):
    # 依條件查詢使用者的健康紀錄
    conn = get_conn()
    c = conn.cursor()
    
    query = "SELECT * FROM records WHERE name = ?"
    params = [name]

    # 關鍵字搜尋
    if search_query:
        query += " AND (notes LIKE ? OR mood LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%"])

    # 日期區間篩選
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    # 排序方式
    query += f" ORDER BY date {sort_order}, id {sort_order}"
    
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_record(record_id, data):
    # 更新指定 ID 的健康紀錄
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        UPDATE records SET
            name = ?, date = ?, sleep_hours = ?, water_ml = ?, steps = ?, mood = ?, 
            weight = ?, height = ?, calories = ?, body_fat = ?, sys_bp = ?, dia_bp = ?,
            muscle_mass = ?, smm = ?, ffm = ?, smi = ?, protein = ?, bone_mass = ?, 
            visceral_fat = ?, body_water = ?, ecw_ratio = ?, bmr = ?, body_age = ?, notes = ?
        WHERE id = ?
    ''', (
        data.get('name'), 
        data.get('date'), 
        _safe_float(data.get('sleep_hours')), 
        _safe_int(data.get('water_ml')), 
        _safe_int(data.get('steps')), 
        data.get('mood'), 
        _safe_float(data.get('weight')),
        _safe_float(data.get('height')),
        _safe_int(data.get('calories')),
        _safe_float(data.get('body_fat')),
        _safe_int(data.get('sys_bp')),
        _safe_int(data.get('dia_bp')),
        _safe_float(data.get('muscle_mass')),
        _safe_float(data.get('smm')),
        _safe_float(data.get('ffm')),
        _safe_float(data.get('smi')),
        _safe_float(data.get('protein')),
        _safe_float(data.get('bone_mass')),
        _safe_int(data.get('visceral_fat')),
        _safe_float(data.get('body_water')),
        _safe_float(data.get('ecw_ratio')),
        _safe_int(data.get('bmr')),
        _safe_int(data.get('body_age')),
        data.get('notes'),
        record_id
    ))
    conn.commit()
    updated_rows = c.rowcount
    conn.close()
    return updated_rows > 0


def get_records(limit=200):
    # 取得最近的健康紀錄
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM records ORDER BY date DESC, id DESC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_record_by_id(record_id):
    # 依 ID 取得單筆紀錄
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM records WHERE id = ?', (record_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_record(record_id):
    # 刪除指定 ID 的紀錄
    conn = get_conn()
    c = conn.cursor()
    c.execute('DELETE FROM records WHERE id = ?', (record_id,))
    conn.commit()
    conn.close()
    return True


# ========================
# 輔助轉型函數
# ========================

def _safe_float(v):
    # 安全轉成 float，失敗回傳 None
    try:
        if v is None or str(v).strip() == '':
            return None
        return float(v)
    except:
        return None


def _safe_int(v):
    # 安全轉成 int，失敗回傳 None
    try:
        if v is None or str(v).strip() == '':
            return None
        return int(float(v))
    except:
        return None
