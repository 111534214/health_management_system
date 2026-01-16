# utils.py

def validate_record(data):
    # 1. 必填欄位檢查
    if not data.get('name') or not data.get('date'):
        return False, "姓名與日期為必填項目。"
    
    # 2. 數值合法性檢查
    try:
        # 檢查睡眠 (0-24)
        if data.get('sleep_hours'):
            s = float(data['sleep_hours'])
            if s < 0 or s > 24: return False, "睡眠時數不合理。"
            
        # 檢查不可為負數的整數欄位 (加入 visceral_fat, bmr, body_age)
        int_fields = ['steps', 'calories', 'water_ml', 'sys_bp', 'dia_bp', 'visceral_fat', 'bmr', 'body_age']
        for key in int_fields:
            val = data.get(key)
            if val and str(val).strip() != '': # 確保不是空字串
                if float(val) < 0: return False, f"{key} 不能為負數。"
        
        # 檢查不可為負數的浮點數欄位 (加入 muscle_mass, smi, protein, bone_mass 等)
        float_fields = ['weight', 'height', 'body_fat', 'muscle_mass', 'smm', 'ffm', 'smi', 'protein', 'bone_mass', 'body_water', 'ecw_ratio']
        for key in float_fields:
            val = data.get(key)
            if val and str(val).strip() != '':
                if float(val) < 0: return False, f"{key} 數值不可為負。"
                
    except (ValueError, TypeError):
        return False, "部分數值格式錯誤，請輸入數字。"

    return True, ""
