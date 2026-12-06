import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Video Studio")
st.caption("Enter a matchup topic (such as PAK vs IND), generate the idea & prompt plan, verify side-specific player portraits, add music, and export a 9:16 MP4.")

if "video_plan" not in st.session_state:
    st.session_state.video_plan = None
if "video_mp4" not in st.session_state:
    st.session_state.video_mp4 = None

c_top1, c_top2, c_top3 = st.columns([2.0, 1.0, 1.0])
with c_top1:
    topic = st.text_input("Topic", placeholder="e.g., PAK vs IND")
with c_top2:
    duration_sec = st.selectbox("Duration", options=[15, 20, 24, 30], index=2, format_func=lambda s: f"{s} sec")
with c_top3:
    transition_style = st.selectbox("Transition", options=["Crossfade", "Smooth Wipe"], index=0)

music_file = st.file_uploader("Background Music (Optional — auto beat generated if omitted)", type=["mp3", "wav", "m4a"])

if st.button("1. Build Idea, Prompt & Verify Side Images", type="primary"):
    if not topic.strip():
        st.error("Please enter a topic first.")
    else:
        with st.spinner("Creating idea, prompt plan, and verifying side-specific portraits..."):
            st.session_state.video_plan = vbuilder.create_idea_and_prompt_plan(topic.strip(), duration_sec=int(duration_sec))
            st.session_state.video_mp4 = None

plan = st.session_state.video_plan
if plan is not None:
    st.subheader("Idea & Generated Prompt")
    st.info(plan["idea"])
    st.text_area("Generated Video Prompt", value=plan["prompt"], height=130)

    st.subheader("Side Verification")
    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown(f"**Left Side — {plan['left_side']}**")
        for item in plan["left_items"]:
            badge = "✅" if item["image"] else "⚠️"
            st.write(f"{badge} **{item['player']}** — {item['status']}")
            if item["image"]:
                st.image(item["image"], width=120)

    with col_r:
        st.markdown(f"**Right Side — {plan['right_side']}**")
        for item in plan["right_items"]:
            badge = "✅" if item["image"] else "⚠️"
            st.write(f"{badge} **{item['player']}** — {item['status']}")
            if item["image"]:
                st.image(item["image"], width=120)

    if st.button("2. Render 9:16 MP4 with Music", type="primary"):
        prog = st.progress(0.0, text="Rendering 9:16 MP4...")
        m_bytes = music_file.getvalue() if music_file else None
        m_ext = f".{music_file.name.rsplit('.', 1)[-1].lower()}" if music_file and "." in music_file.name else ".mp3"
        mp4_out, msg = vbuilder.render_verified_matchup_video(
            plan=plan,
            transition_style=transition_style,
            duration_sec=int(duration_sec),
            fps=24,
            custom_music_bytes=m_bytes,
            custom_music_ext=m_ext,
            progress_callback=lambda p, txt: prog.progress(p, text=txt),
        )
        prog.empty()
        if mp4_out:
            st.session_state.video_mp4 = mp4_out
            st.success("9:16 MP4 rendered successfully.")
        else:
            st.warning(msg)

if st.session_state.video_mp4:
    st.subheader("Final 9:16 Video")
    st.video(st.session_state.video_mp4)
    st.download_button(
        label="Download 9:16 Short (.mp4)",
        data=st.session_state.video_mp4,
        file_name="matchup_short_9x16.mp4",
        mime="video/mp4",
        type="primary",
    )