"""หน้าประกาศรายชื่อผู้ผ่านเกณฑ์รับเกียรติบัตร (สาธารณะ ไม่ต้อง Login)

แสดงเฉพาะผู้ที่ผ่านเกณฑ์แล้วเท่านั้น และแสดงแค่ ชื่อ / ระดับ / วันที่ผ่าน
ห้ามเพิ่มข้อมูลอื่นในหน้านี้ (เบอร์โทร, นาทีสะสม, คนที่ยังไม่ผ่าน ฯลฯ) เพราะเป็นหน้าเปิดสาธารณะ (PDPA)
ตัวเลขทั้งหมดมาจาก stats / org_stats ชุดเดียวกับหน้า Admin จึงตรงกันเสมอ
"""
import pandas as pd
import streamlit as st

import config
import data_loader
import org_loader
import org_stats
import projects
import stats
from ui.formatting import cert_status_label

CERT_TYPE_100 = "เกณฑ์ 100%"
CERT_TYPE_80 = "เกณฑ์ 80%"


def _started_projects():
    """โครงการที่เริ่มแล้วเท่านั้น (โครงการที่ยังไม่เริ่มไม่มีใครผ่าน ไม่ต้องให้เลือก)"""
    today = pd.Timestamp.now(tz=config.TZ_TH).tz_localize(None).normalize()
    return [k for k, p in config.PROJECTS.items() if p["start"] is None or pd.Timestamp(p["start"]) <= today]


@st.cache_data(ttl=600, show_spinner=False)
def _certified_people(project_key):
    """รายชื่อผู้ผ่านเกณฑ์รายบุคคลของโครงการ: [{name, level, date}] เฉพาะคนที่ผ่านแล้ว"""
    _, df_log = data_loader.load_data()
    df_log = projects.filter_by_date(df_log, 'วันที่ปฏิบัติ', project_key)
    if df_log.empty:
        return []
    as_of_date = projects.reference_date(project_key)
    rows = []
    for name in df_log['เลือกชื่อผู้ปฏิบัติ'].dropna().unique():
        if not str(name).strip():
            continue
        user_stats = stats.calculate_user_stats(df_log, name, as_of_date)
        if user_stats['cert_level'] is not None:
            rows.append({"name": name, "level": user_stats['cert_level'], "date": user_stats['first_certified_date']})
    return rows


@st.cache_data(ttl=600, show_spinner=False)
def _certified_companies(project_key):
    """รายชื่อองค์กรที่ผ่านเกณฑ์ของโครงการ: [{name, date}]"""
    df_org_log = projects.filter_by_date(org_loader.load_org_data(), 'วันที่ทำ', project_key)
    if df_org_log.empty:
        return []
    as_of_date = projects.reference_date(project_key)
    rows = []
    for company in df_org_log['บริษัท'].dropna().unique():
        if not str(company).strip():
            continue
        company_stats = org_stats.calculate_company_stats(df_org_log, company, as_of_date=as_of_date)
        if company_stats['is_qualified']:
            rows.append({"name": company, "date": company_stats['first_qualified_date']})
    return rows


def _filter_by_search(rows, query):
    query = query.strip().lower()
    return [r for r in rows if query in str(r["name"]).lower()] if query else rows


def _render_list(rows, name_col, show_level=False, searching=False):
    """ตารางรายชื่อ: ลำดับ / ชื่อ / (ระดับ) / วันที่ผ่าน เรียงตามชื่อ (คลิกหัวคอลัมน์เพื่อเรียงตามระดับได้)"""
    if not rows:
        st.caption("ไม่พบชื่อที่ค้นหา" if searching else "ยังไม่มีรายชื่อ")
        return
    rows = sorted(rows, key=lambda r: str(r["name"]))
    data = {
        'ลำดับ': range(1, len(rows) + 1),
        name_col: [r["name"] for r in rows],
    }
    if show_level:
        data['ระดับ'] = [cert_status_label(r["level"]) for r in rows]
    data['วันที่ผ่านเกณฑ์'] = [r["date"] for r in rows]
    # ความกว้างคอลัมน์ใช้ small/medium/large (รองรับ Streamlit 1.37 ตาม requirements) ไม่ใช้ค่าพิกเซล
    column_config = {
        'ลำดับ': st.column_config.NumberColumn(width="small"),
        name_col: st.column_config.TextColumn(width="large"),
        'วันที่ผ่านเกณฑ์': st.column_config.DateColumn(format="DD/MM/YYYY", width="small"),
    }
    if show_level:
        column_config['ระดับ'] = st.column_config.TextColumn(width="large")
    st.dataframe(
        pd.DataFrame(data),
        use_container_width=True,
        hide_index=True,
        column_config=column_config,
        # สูงพอให้เห็นทุกแถวโดยไม่ต้องเลื่อนในตาราง (35px/แถว + หัวตาราง)
        height=min(38 + 35 * len(rows), 800),
    )


def _build_csv(people, companies):
    """ไฟล์รายชื่อสำหรับทำเกียรติบัตร (ข้อมูลเท่าที่แสดงบนหน้านี้เท่านั้น) UTF-8 BOM ให้ Excel อ่านภาษาไทยได้"""
    rows = [{
        'ประเภท': 'บุคคล',
        'ชื่อ': p["name"],
        'เกียรติบัตร': CERT_TYPE_100 if p["level"] == config.CERT_LEVEL_100 else CERT_TYPE_80,
        'ต่อเนื่อง 30 วัน': 'ใช่' if p["level"] in (config.CERT_LEVEL_100, config.CERT_LEVEL_80_STREAK) else '',
        'วันที่ผ่านเกณฑ์': p["date"].strftime("%d/%m/%Y") if p["date"] is not None else '',
    } for p in sorted(people, key=lambda r: str(r["name"]))]
    rows += [{
        'ประเภท': 'องค์กร',
        'ชื่อ': c["name"],
        'เกียรติบัตร': 'ประกาศเกียรติคุณ',
        'ต่อเนื่อง 30 วัน': '',
        'วันที่ผ่านเกณฑ์': c["date"].strftime("%d/%m/%Y") if c["date"] is not None else '',
    } for c in sorted(companies, key=lambda r: str(r["name"]))]
    return pd.DataFrame(rows).to_csv(index=False).encode('utf-8-sig')


def announcement_page():
    st.title("📜 ประกาศรายชื่อผู้ผ่านเกณฑ์")

    project_keys = _started_projects()
    default_key = config.DEFAULT_PROJECT if config.DEFAULT_PROJECT in project_keys else project_keys[-1]
    project_key = st.radio(
        "โครงการ",
        project_keys,
        index=project_keys.index(default_key),
        format_func=lambda k: config.PROJECTS[k]["name"],
        horizontal=True,
        key="announce_project",
        label_visibility="collapsed",
    )
    as_of_date = projects.reference_date(project_key)
    st.caption(
        f"{config.PROJECTS[project_key]['name']} · ข้อมูล ณ วันที่ {as_of_date.strftime('%d/%m/%Y')} "
        "· รายชื่ออัปเดตอัตโนมัติทุก 10 นาที"
    )

    with st.spinner("กำลังโหลดรายชื่อ..."):
        people = _certified_people(project_key)
        try:
            companies = _certified_companies(project_key)
        except Exception:
            # ชีตองค์กรไม่ได้ตั้งค่า/โหลดไม่ได้ ไม่ควรทำให้ประกาศรายบุคคลพังไปด้วย
            companies = []

    c1, c2 = st.columns(2)
    c1.metric("👤 บุคคลที่ผ่านเกณฑ์", f"{len(people):,} คน")
    c2.metric("🏢 องค์กรที่ผ่านเกณฑ์", f"{len(companies):,} แห่ง")

    query = st.text_input("🔍 ค้นหาชื่อ", placeholder="พิมพ์ชื่อหรือนามสกุล")
    searching = bool(query.strip())

    st.subheader("👤 ระดับบุคคล (เกียรติบัตร)")
    st.caption(
        f"⭐ เกณฑ์ 100% = ปฏิบัติต่อเนื่อง 30 วัน ครบทุกรอบ ({config.CERT_FULL_MINUTES_IN_30D} นาที) · "
        f"🏆 เกณฑ์ 80% = สะสมอย่างน้อย {config.CERT_TARGET_MINUTES_IN_30D} นาที ภายใน 30 วัน · 🔥 = ปฏิบัติต่อเนื่องครบ 30 วัน"
    )
    _render_list(_filter_by_search(people, query), 'ชื่อ-นามสกุล', show_level=True, searching=searching)

    st.subheader("🏢 ระดับองค์กร (ประกาศเกียรติคุณ)")
    st.caption(f"ส่งรายงานอย่างน้อย {config.ORG_TARGET_DAYS} วัน ภายใน {config.ORG_WINDOW_BUSINESS_DAYS} วันทำการ")
    _render_list(_filter_by_search(companies, query), 'หน่วยงาน/องค์กร', searching=searching)

    st.divider()
    st.download_button(
        "⬇️ ดาวน์โหลดรายชื่อ (CSV)",
        data=_build_csv(people, companies),
        file_name=f"certified_{project_key}_{as_of_date.strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )
    st.caption("หากพบชื่อสะกดผิด หรือมีข้อสงสัย กรุณาติดต่อผู้ดูแลโครงการ")
