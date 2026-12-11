"""แบ่งข้อมูลตามโครงการ (49 ล้านนาที / 76 ล้านนาที) จากฟอร์มและชีตชุดเดียวกัน

ทุกโครงการใช้ข้อมูลชุดเดียวกัน ต่างกันแค่ช่วงวันที่ใน config.PROJECTS
- บันทึกผล: ตัดตามวันที่ปฏิบัติ/วันที่ทำ
- ทะเบียน: คนที่สมัครหลังโครงการจบไปแล้ว (ประทับเวลา > วันจบ) ไม่ถือเป็นผู้เข้าร่วมโครงการนั้น
"""
import pandas as pd

import config


def get_project(key):
    return config.PROJECTS[key]


def filter_by_date(df, date_col, project_key):
    """เหลือเฉพาะแถวที่ date_col อยู่ในช่วงวันที่ของโครงการ (รวมวันเริ่มและวันจบ)"""
    if df.empty or date_col not in df.columns:
        return df
    project = get_project(project_key)
    dates = df[date_col].dt.normalize()
    mask = pd.Series(True, index=df.index)
    if project["start"] is not None:
        mask &= dates >= pd.Timestamp(project["start"])
    if project["end"] is not None:
        mask &= dates <= pd.Timestamp(project["end"])
    return df[mask].reset_index(drop=True)


def filter_registration(df_reg, project_key):
    """ตัดคนที่สมัครหลังวันจบโครงการออก (คนเก่าใช้รายชื่อเดิมต่อได้ทุกโครงการ)

    แถวที่ไม่มีประทับเวลา (อ่านไม่ได้) เก็บไว้ ไม่ตัดทิ้ง
    """
    project = get_project(project_key)
    if df_reg.empty or project["end"] is None or 'ประทับเวลา' not in df_reg.columns:
        return df_reg
    registered_after_end = df_reg['ประทับเวลา'].dt.normalize() > pd.Timestamp(project["end"])
    return df_reg[~registered_after_end].reset_index(drop=True)


def available_projects(df_reg, username, is_admin):
    """โครงการที่ผู้ใช้คนนี้เลือกดูได้: แอดมินเห็นทุกโครงการ ผู้ใช้ทั่วไปไม่เห็นโครงการที่จบก่อนตัวเองสมัคร"""
    keys = list(config.PROJECTS.keys())
    if is_admin or df_reg.empty:
        return keys
    return [k for k in keys if username in set(filter_registration(df_reg, k)['ชื่อ_นามสกุล'])] or keys[-1:]


def reference_date(project_key):
    """วันอ้างอิงของโครงการ ใช้แทน "วันนี้" ในการคำนวณ (ไม่ได้ทำมากี่วัน, ตารางรายเดือน, ปฏิทิน)

    โครงการที่จบแล้วใช้วันจบโครงการ ไม่งั้น "ไม่ได้ทำสมาธิมา X วัน" จะนับเพิ่มไปเรื่อยๆ หลังโครงการจบ
    """
    now = pd.Timestamp.now(tz=config.TZ_TH).tz_localize(None)
    end = get_project(project_key)["end"]
    if end is not None and now.normalize() > pd.Timestamp(end):
        return pd.Timestamp(end)
    return now
