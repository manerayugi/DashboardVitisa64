"""หน้าภาพรวมโครงการสำหรับ Admin: การ์ดสรุปภาพรวม + ตารางสถิติผู้เข้าร่วมทั้งหมด"""
import pandas as pd
import streamlit as st

import stats
import config
from ui.formatting import as_nullable_int, cert_status_label
from ui.styles import apply_styles, highlight_certified, style_streak_days


def _collect_all_usernames(df_reg, df_log):
    """รวมรายชื่อผู้ใช้จากทั้งฟอร์มลงทะเบียนและฟอร์มบันทึกผล (เผื่อมีคนทำ log ไว้แต่ยังไม่ได้ลงทะเบียน)"""
    all_users = set()
    if df_reg is not None and not df_reg.empty and 'ชื่อ_นามสกุล' in df_reg.columns:
        all_users.update(df_reg['ชื่อ_นามสกุล'].dropna().tolist())
    if df_log is not None and not df_log.empty and 'เลือกชื่อผู้ปฏิบัติ' in df_log.columns:
        all_users.update(df_log['เลือกชื่อผู้ปฏิบัติ'].dropna().tolist())
    return all_users


def _build_summary_table(df_log, all_users, as_of_date):
    """สร้างตารางสรุปสถิติรายบุคคล 1 แถวต่อ 1 คน สำหรับตาราง Admin"""
    summary_data = []
    level_counts = {config.CERT_LEVEL_100: 0, config.CERT_LEVEL_80_STREAK: 0, config.CERT_LEVEL_80: 0}

    for user in all_users:
        if str(user).strip() == "":
            continue
        user_stats = stats.calculate_user_stats(df_log, user, as_of_date)
        if user_stats['cert_level'] in level_counts:
            level_counts[user_stats['cert_level']] += 1

        best_period = f"{user_stats['cert_window_start']} - {user_stats['cert_window_end']}" if user_stats['cert_window_start'] != "-" else "-"

        summary_data.append({
            'ชื่อ-นามสกุล': user,
            'สถานะเกียรติบัตร': cert_status_label(user_stats['cert_level']),
            'วันที่ผ่านเกณฑ์ครั้งแรก': user_stats['first_certified_date'],
            'นาทีสะสม (รวม)': user_stats['total_minutes'],
            'จำนวนวันที่ทำ (รวม)': user_stats['total_days'],
            'ต่อเนื่องสูงสุด (วัน)': user_stats['max_streak_days'],
            'นาทีสูงสุด (รอบ 30 วัน)': user_stats['cert_window_minutes'],
            'รอบ 30 วันที่ดีที่สุด': best_period,
            'ช่วงวันที่ทำต่อเนื่อง': user_stats['max_streak_period'],
            'นาทีรวมช่วงต่อเนื่อง': user_stats['minutes_in_max_streak'],
            'ไม่ได้ทำสมาธิมา (วัน)': user_stats['days_since_last_practice'],
        })

    return summary_data, level_counts


def _render_summary_table(summary_data, monthly_table):
    df_summary = pd.DataFrame(summary_data)
    df_summary = df_summary.sort_values(by='ชื่อ-นามสกุล', ascending=True).reset_index(drop=True)
    df_summary['ไม่ได้ทำสมาธิมา (วัน)'] = as_nullable_int(df_summary['ไม่ได้ทำสมาธิมา (วัน)'])

    if not monthly_table.empty:
        month_cols = [c for c in monthly_table.columns if c != 'ชื่อ-นามสกุล']
        df_summary = df_summary.merge(monthly_table, on='ชื่อ-นามสกุล', how='left')
        df_summary[month_cols] = df_summary[month_cols].fillna(0).astype(int)

    df_summary.insert(0, 'ลำดับ', range(1, len(df_summary) + 1))

    styled_summary = apply_styles(df_summary, [
        (highlight_certified, ['สถานะเกียรติบัตร']),
        (style_streak_days, ['ต่อเนื่องสูงสุด (วัน)']),
    ])
    st.dataframe(
        styled_summary,
        use_container_width=True,
        hide_index=True,
        # เก็บเป็น datetime จริงไว้ (ไม่ format เป็น string) เพื่อให้กดหัวคอลัมน์เรียงลำดับได้ถูกต้อง
        column_config={'วันที่ผ่านเกณฑ์ครั้งแรก': st.column_config.DateColumn(format="DD/MM/YYYY")},
    )


def admin_dashboard(df_reg, df_log, as_of_date):
    """แดชบอร์ดภาพรวมโครงการ: จำนวนคนลงทะเบียน/เริ่มปฏิบัติ/ผ่านเกณฑ์ และตารางสถิติรายคนทั้งหมด"""
    st.header("👑 Admin Dashboard: ภาพรวมโครงการ")
    admin_stats = stats.calculate_admin_stats(df_log)
    total_registered = len(df_reg['ชื่อ_นามสกุล'].dropna().unique()) if not df_reg.empty else 0

    all_users = _collect_all_usernames(df_reg, df_log)
    summary_data, level_counts = _build_summary_table(df_log, all_users, as_of_date)
    cert_achievers = sum(level_counts.values())
    monthly_table = stats.calculate_users_monthly_table(df_log, all_users, as_of_date)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric(label="📝 ลงทะเบียนทั้งหมด", value=f"{total_registered:,} คน")
    with c2:
        st.metric(label="👥 เริ่มปฏิบัติแล้ว", value=f"{admin_stats['total_users']:,} คน")
    with c3:
        st.metric(label="🌟 นาทีสะสมรวม", value=f"{admin_stats['total_minutes']:,} นาที")
    with c4:
        st.metric(label="🏆 ผ่านเกณฑ์แล้ว", value=f"{cert_achievers:,} คน")
        st.caption(
            f"⭐ 100%: {level_counts[config.CERT_LEVEL_100]:,} · "
            f"🔥 80% ต่อเนื่อง: {level_counts[config.CERT_LEVEL_80_STREAK]:,} · "
            f"🏆 80%: {level_counts[config.CERT_LEVEL_80]:,}"
        )

    st.divider()
    st.subheader("📋 ตารางสรุปข้อมูลสถิติผู้เข้าร่วมโครงการ")

    if summary_data:
        _render_summary_table(summary_data, monthly_table)
    else:
        st.info("ยังไม่มีข้อมูลการปฏิบัติในโครงการ")
