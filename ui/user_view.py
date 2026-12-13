"""หน้าสรุปผลรายบุคคล: การ์ดสถิติ, ปฏิทิน, และตารางประวัติการบันทึกผล"""
import streamlit as st

import config
import stats
from ui.calendar import render_calendar
from ui.formatting import format_days_since
from ui.styles import apply_styles, style_status, style_total_sessions


def _render_certification_banner(user_stats):
    """แถบแสดงสถานะเกียรติบัตร: แสดงความยินดีตามระดับที่ผ่าน หรือความคืบหน้าใน 30 วันล่าสุดถ้ายังไม่ผ่าน"""
    target = config.CERT_TARGET_MINUTES_IN_30D
    full = config.CERT_FULL_MINUTES_IN_30D
    days = config.CERT_TARGET_STREAK
    level = user_stats['cert_level']

    if level is None:
        recent = user_stats['recent_30d_minutes']
        st.markdown(
            f"**เป้าหมายเกียรติบัตร:** สะสมให้ครบ {target} นาที ภายในช่วง {days} วัน "
            f"(ทำต่อเนื่องครบ {days} วันจะได้เครื่องหมาย 🔥 เพิ่ม)"
        )
        st.progress(min(recent / target, 1.0))
        st.caption(f"{days} วันล่าสุดสะสมได้ {recent:,} นาที อีกเพียง **{target - recent:,}** นาทีก็ผ่านเกณฑ์แล้ว สู้ๆ ครับ 🙏")
        return

    if level == config.CERT_LEVEL_100:
        message = f"🎉 **สุดยอด!** ท่านปฏิบัติต่อเนื่องครบ {days} วัน ทุกรอบ ทุกวัน ({full} นาที) ผ่านเกณฑ์ 100%"
        next_step = None
    elif level == config.CERT_LEVEL_80_STREAK:
        message = f"🎉 **ยอดเยี่ยม!** ท่านปฏิบัติต่อเนื่องครบ {days} วัน สะสม {target} นาทีขึ้นไป ผ่านเกณฑ์ 80% 🔥"
        next_step = f"⭐ ทำครบ 3 รอบทุกวัน ต่อเนื่อง {days} วัน ({full} นาที) เพื่อผ่านเกณฑ์ 100%"
    else:
        message = f"🎉 **ขอแสดงความยินดี!** ท่านสะสมครบ {target} นาทีภายใน {days} วัน ผ่านเกณฑ์ 80% รับเกียรติบัตร"
        next_step = (
            f"🔥 ทำต่อเนื่องครบ {days} วัน เพื่อรับเครื่องหมายต่อเนื่อง "
            f"(ต่อเนื่องสูงสุดของท่านตอนนี้ {user_stats['max_streak_days']:,} วัน)"
        )

    st.success(message, icon="🏆")
    if next_step:
        st.caption(next_step)
    # โชว์ลูกโป่งครั้งเดียวต่อ session กันไม่ให้เด้งซ้ำทุกครั้งที่หน้าจอ rerun
    if 'balloons_shown' not in st.session_state:
        st.balloons()
        st.session_state['balloons_shown'] = True


def _render_history_table(user_log):
    """ตารางประวัติการบันทึกผลรายวัน (เช้า/กลางวัน/เย็น/รวม) พร้อมสีไฮไลต์สถานะ"""
    if user_log.empty:
        st.info("ยังไม่มีข้อมูลการบันทึกผลสมาธิครับ")
        return

    df_display = user_log[['วันที่ปฏิบัติ', 'max คะแนนรอบ เช้า', 'max คะแนนรอบ กลางวัน', 'max คะแนนรอบ เย็น', 'รวมของวันนั้น']].copy()
    df_display = df_display.rename(columns={
        'max คะแนนรอบ เช้า': 'เช้า', 'max คะแนนรอบ กลางวัน': 'กลางวัน', 'max คะแนนรอบ เย็น': 'เย็น'
    })
    df_display['วันที่ปฏิบัติ'] = df_display['วันที่ปฏิบัติ'].dt.strftime('%d/%m/%Y')
    for col in ['เช้า', 'กลางวัน', 'เย็น']:
        df_display[col] = df_display[col].apply(lambda x: 'ทำแล้ว' if x == 1 else 'ไม่ได้ทำ')

    styled_df = apply_styles(df_display, [
        (style_status, ['เช้า', 'กลางวัน', 'เย็น']),
        (style_total_sessions, ['รวมของวันนั้น']),
    ])
    st.dataframe(styled_df, use_container_width=True, hide_index=True)


def user_dashboard(df_log, target_username, as_of_date, start_date=None):
    """หน้าแดชบอร์ดของผู้ปฏิบัติ 1 คน (ใช้ทั้งในแท็บส่วนตัว และตอน Admin เลือกดูรายคน)

    as_of_date (pd.Timestamp) = วันอ้างอิงของโครงการ, start_date (datetime.date) = วันเริ่มโครงการ (ดู projects.py)
    """
    st.header(f"สถิติของ: {target_username}")
    user_stats = stats.calculate_user_stats(df_log, target_username, as_of_date)

    _render_certification_banner(user_stats)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric(label="📅 วันที่ปฏิบัติ (รวม)", value=f"{user_stats['total_days']:,} วัน")
    with c2:
        st.metric(label="⏱️ นาทีสะสม (รวม)", value=f"{user_stats['total_minutes']:,} นาที")
    with c3:
        st.metric(label="🔥 ทำต่อเนื่องสูงสุด", value=f"{user_stats['max_streak_days']:,} วัน", delta=user_stats['max_streak_period'], delta_color="off")
    with c4:
        st.metric(label="🌟 นาทีรวมช่วงต่อเนื่อง", value=f"{user_stats['minutes_in_max_streak']:,} นาที", delta="คิดจากรอบต่อเนื่องสูงสุด", delta_color="off")
    with c5:
        st.metric(label="⏳ ไม่ได้ทำสมาธิมา", value=format_days_since(user_stats['days_since_last_practice']))

    st.divider()
    render_calendar(user_stats['log_data'], as_of_date.date(), start_date)

    st.subheader("📋 ประวัติการบันทึกผล")
    _render_history_table(user_stats['log_data'])
