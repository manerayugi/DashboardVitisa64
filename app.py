"""ไฟล์หลัก (Main/Routing): จัดการ session, sidebar, และสลับหน้าจอตามสิทธิ์ผู้ใช้

มี 2 หน้า (st.navigation): แดชบอร์ด (ต้อง Login) และประกาศรายชื่อผู้ผ่านเกณฑ์ (สาธารณะ ดู ui/announcement_view.py)
"""
import datetime
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

import auth
import config
import data_loader
import org_loader
import projects
from ui.admin_view import admin_dashboard
from ui.announcement_view import announcement_page
from ui.org_view import org_dashboard
from ui.user_view import user_dashboard

st.set_page_config(page_title="Dashboard วิทิสาสมาธิ64", page_icon="🧘‍♂️", layout="wide")


def _render_sidebar(df_reg):
    """Sidebar: ทักทาย, เลือกโครงการ, ปุ่มโหลดข้อมูลใหม่ (เคลียร์ cache), และปุ่มออกจากระบบ

    คืนค่า key ของโครงการที่เลือก (ดู config.PROJECTS)
    """
    with st.sidebar:
        # เบอร์เดียวมีหลายชื่อ (เช่น ครอบครัวใช้เบอร์ร่วมกัน) -> ให้เลือกว่าจะดูข้อมูลของใคร
        user_names = st.session_state.get("user_names", [])
        if len(user_names) > 1:
            st.session_state['username'] = st.selectbox("👤 เบอร์นี้มีหลายชื่อ เลือกชื่อของท่าน:", user_names, key="selected_username")
        st.write(f"สวัสดี, **{st.session_state['username']}**")
        if st.session_state.get("is_admin"):
            st.success("👑 สิทธิ์ผู้ดูแลระบบ")

        st.divider()

        project_keys = projects.available_projects(
            df_reg, st.session_state['username'], st.session_state.get("is_admin", False)
        )
        default_key = config.DEFAULT_PROJECT if config.DEFAULT_PROJECT in project_keys else project_keys[0]
        project_key = st.radio(
            "📂 **เลือกโครงการ**",
            project_keys,
            index=project_keys.index(default_key),
            format_func=lambda k: config.PROJECTS[k]["name"],
            key="project_key",
        )

        st.divider()

        st.write("🔄 **อัปเดตข้อมูล**")
        if 'last_refresh' not in st.session_state:
            st.session_state['last_refresh'] = datetime.datetime.now(config.TZ_TH).strftime("%d/%m/%Y %H:%M:%S")

        st.caption(f"ล่าสุด: {st.session_state['last_refresh']}")

        if st.button("โหลดข้อมูลใหม่", use_container_width=True):
            data_loader.load_data.clear()  # สั่งเคลียร์ Cache ของฟังก์ชันดึงข้อมูล
            org_loader.load_org_data.clear()
            org_loader.load_org_registration.clear()
            st.session_state['last_refresh'] = datetime.datetime.now(config.TZ_TH).strftime("%d/%m/%Y %H:%M:%S")
            st.rerun()

        st.divider()
        if st.button("🚪 ออกจากระบบ", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    return project_key


def _render_admin_tabs(df_reg, df_log, project_key, as_of_date, start_date):
    tab_user, tab_admin, tab_org = st.tabs(["👤 ข้อมูลรายบุคคล", "👑 ภาพรวมโครงการ (Admin)", "🏢 องค์กรภายนอก (Admin)"])

    with tab_user:
        if df_reg is not None:
            user_list = sorted(df_reg['ชื่อ_นามสกุล'].dropna().unique().tolist())
            default_idx = user_list.index(st.session_state['username']) if st.session_state['username'] in user_list else 0
            selected_user = st.selectbox("🔍 เลือกผู้ปฏิบัติสมาธิเพื่อดูข้อมูล:", user_list, index=default_idx)
            user_dashboard(df_log, selected_user, as_of_date, start_date)

    with tab_admin:
        admin_dashboard(df_reg, df_log, as_of_date)

    with tab_org:
        # เรียกใน _render_admin_tabs (แอดมินเท่านั้น) ผู้ใช้ทั่วไปจะไม่โดนดึงข้อมูลนี้เลย
        # ยิง 2 ชีตพร้อมกันแทนที่จะรอทีละอัน (ทั้งคู่แคชแยกกันอยู่แล้ว แค่เรียกพร้อมกันตอน cache หมดอายุ)
        with ThreadPoolExecutor(max_workers=2) as executor:
            org_log_future = executor.submit(org_loader.load_org_data)
            org_reg_future = executor.submit(org_loader.load_org_registration)
            df_org_log = projects.filter_by_date(org_log_future.result(), 'วันที่ทำ', project_key)
            org_dashboard(df_org_log, org_reg_future.result(), as_of_date, start_date)


def _render_user_tab(df_log, as_of_date, start_date):
    tab_user, = st.tabs(["👤 ข้อมูลส่วนตัว"])
    with tab_user:
        user_dashboard(df_log, st.session_state['username'], as_of_date, start_date)


def main():
    # โหลดข้อมูลมารอไว้เลยตั้งแต่เปิดหน้าเว็บ (เพื่อสร้าง Cache ทันที)
    # load_data() ดักข้อผิดพลาดเองแล้ว จะคืน DataFrame ว่างแทนการโยน exception ออกมา
    # spinner โชว์เฉพาะตอน cache หมดอายุ/ครั้งแรก (ปกติจะเร็วเพราะแคชไว้แล้ว 10 นาที)
    with st.spinner("กำลังโหลดข้อมูล..."):
        df_reg, df_log = data_loader.load_data()

    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False

    if not st.session_state["logged_in"]:
        auth.login_page()
        return

    project_key = _render_sidebar(df_reg)
    st.title(f"🧘‍♂️ {config.PROJECTS[project_key]['name']}")

    # ตัดข้อมูลเหลือเฉพาะโครงการที่เลือก (สถิติ/streak/เกียรติบัตรทุกตัวจะคำนวณแยกโครงการอัตโนมัติ)
    df_reg = projects.filter_registration(df_reg, project_key)
    df_log = projects.filter_by_date(df_log, 'วันที่ปฏิบัติ', project_key)
    as_of_date = projects.reference_date(project_key)
    start_date = config.PROJECTS[project_key]["start"]

    # ควบคุมการแสดงผลตามสิทธิ์
    if st.session_state.get("is_admin", False):
        _render_admin_tabs(df_reg, df_log, project_key, as_of_date, start_date)
    else:
        _render_user_tab(df_log, as_of_date, start_date)


def run():
    page = st.navigation([
        st.Page(main, title="แดชบอร์ด", icon="🧘", default=True),
        st.Page(announcement_page, title="ประกาศรายชื่อผู้ผ่านเกณฑ์", icon="📜", url_path="certified"),
    ])
    page.run()


if __name__ == "__main__":
    run()
