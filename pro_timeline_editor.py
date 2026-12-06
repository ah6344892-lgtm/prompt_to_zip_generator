from __future__ import annotations

from io import BytesIO
from typing import Any

from PIL import Image, ImageDraw
import streamlit as st

import video_short_builder as vbuilder


def _make_blank_slate_bytes(title: str = "Custom Scene", accent: str = "Gold") -> bytes:
    rgb = vbuilder.ACCENT_PALETTES.get(accent, (250, 204, 21))
    img = Image.new("RGB", (720, 900), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((36, 36, 684, 864), radius=36, outline=rgb, width=6)
    draw.ellipse((240, 220, 480, 460), fill=(30, 41, 59), outline=rgb, width=4)
    font_lg = vbuilder._load_ttf(34)
    font_sm = vbuilder._load_ttf(22)
    clean_t = (title or "Custom Scene")[:26]
    tb = draw.textbbox((0, 0), clean_t, font=font_lg)
    tw = tb[2] - tb[0]
    draw.text(((720 - tw) // 2, 515), clean_t, fill=(255, 255, 255), font=font_lg)
    sub = "9:16 PRO TIMELINE SLATE"
    sb = draw.textbbox((0, 0), sub, font=font_sm)
    sw = sb[2] - sb[0]
    draw.text(((720 - sw) // 2, 570), sub, fill=rgb, font=font_sm)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def compute_timeline_segments(
    items: list[dict[str, Any]],
    total_duration_sec: int,
    active_mode: str,
    images_per_side: int,
) -> list[dict[str, Any]]:
    """Computes approximate start/end timestamps for selected active timeline clips."""
    if active_mode == "Versus Split":
        selected = vbuilder._select_unique_items(items, limit=max(1, images_per_side * 2))
    else:
        selected = vbuilder._select_unique_items(items, limit=max(1, images_per_side + 4))

    if not selected:
        return []

    weights = [
        max(0.25, float(vbuilder.SceneClip.from_dict(it).duration_weight)) for it in selected
    ]
    w_sum = sum(weights) or float(len(selected))
    segments: list[dict[str, Any]] = []
    cursor = 0.0
    for idx, (raw_item, w_val) in enumerate(zip(selected, weights)):
        clip = vbuilder.SceneClip.from_dict(raw_item)
        span = float(total_duration_sec) * (w_val / w_sum)
        t_start = cursor
        t_end = min(float(total_duration_sec), cursor + span)
        segments.append(
            {
                "index": idx,
                "clip_id": clip.clip_id,
                "label": clip.label,
                "subtitle": clip.subtitle,
                "side": clip.side,
                "motion": clip.motion,
                "transition": clip.transition,
                "weight": clip.duration_weight,
                "start_sec": round(t_start, 2),
                "end_sec": round(t_end, 2),
                "span_sec": round(max(0.2, t_end - t_start), 2),
            }
        )
        cursor = t_end
    return segments


def render_timeline_strip(
    items: list[dict[str, Any]],
    total_duration_sec: int,
    active_mode: str,
    images_per_side: int,
    accent_color: str,
) -> None:
    """Renders a visual horizontal track overview for active timeline clips."""
    segs = compute_timeline_segments(items, total_duration_sec, active_mode, images_per_side)
    if not segs:
        st.caption("No active clips selected on the timeline yet.")
        return

    accent_rgb = vbuilder.ACCENT_PALETTES.get(accent_color, (250, 204, 21))
    accent_hex = f"#{accent_rgb[0]:02x}{accent_rgb[1]:02x}{accent_rgb[2]:02x}"

    st.markdown("#### Timeline Track Overview")
    cols = st.columns(min(len(segs), 5))
    for i, seg in enumerate(segs):
        with cols[i % len(cols)]:
            st.markdown(
                f"""
                <div style="
                    background: rgba(15, 23, 42, 0.85);
                    border-left: 4px solid {accent_hex};
                    border-top: 1px solid rgba(148, 163, 184, 0.22);
                    border-right: 1px solid rgba(148, 163, 184, 0.22);
                    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
                    border-radius: 10px;
                    padding: 8px 10px;
                    margin-bottom: 8px;
                ">
                    <div style="font-size:11px; color:{accent_hex}; font-weight:700;">
                        #{i + 1} • {seg['start_sec']:.1f}s – {seg['end_sec']:.1f}s ({seg['span_sec']:.1f}s)
                    </div>
                    <div style="font-size:13px; color:#f8fafc; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                        {seg['label']}
                    </div>
                    <div style="font-size:11px; color:#94a3b8;">
                        {seg['side']} • {seg['motion']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_pro_timeline_editor(
    plan: dict[str, Any],
    active_mode: str,
    images_per_side: int,
    duration_sec: int,
    accent_color: str,
    nonce: int,
    on_mutated: Any,
) -> None:
    """Full-featured interactive scene/timeline editor for any 9:16 video style."""
    project = vbuilder.StudioProjectState.from_dict(plan)
    items: list[dict[str, Any]] = project.items

    render_timeline_strip(
        items=items,
        total_duration_sec=duration_sec,
        active_mode=active_mode,
        images_per_side=images_per_side,
        accent_color=accent_color,
    )

    with st.expander("➕ Create Custom Scene / Add Slide to Timeline", expanded=False):
        c_new1, c_new2, c_new3 = st.columns([1.3, 1.3, 1.0])
        with c_new1:
            new_title = st.text_input(
                "Scene Headline",
                placeholder="e.g., #1 Crown Moment or Chapter 1",
                key=f"pro_new_title_{nonce}",
            )
        with c_new2:
            new_sub = st.text_input(
                "Subtitle / Tagline",
                placeholder="Optional sub-caption on card",
                key=f"pro_new_sub_{nonce}",
            )
        with c_new3:
            new_side = st.selectbox(
                "Track Group",
                options=["Left", "Right"] if active_mode == "Versus Split" else ["Main"],
                index=0,
                key=f"pro_new_side_{nonce}",
            )

        c_new4, c_new5, c_new6 = st.columns([1.1, 1.1, 1.4])
        with c_new4:
            new_motion = st.selectbox(
                "Motion Preset",
                options=vbuilder.MOTION_STYLES,
                index=1 if active_mode != "Versus Split" else 0,
                key=f"pro_new_motion_{nonce}",
            )
        with c_new5:
            new_trans = st.selectbox(
                "Entry Transition",
                options=vbuilder.TRANSITION_STYLES,
                index=0,
                key=f"pro_new_trans_{nonce}",
            )
        with c_new6:
            new_upload = st.file_uploader(
                "Scene Image (or auto-slate if blank)",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"pro_new_upload_{nonce}",
            )

        if st.button("Add Scene to Timeline", type="primary", key=f"pro_add_scene_btn_{nonce}"):
            clean_lbl = (new_title or "").strip() or (
                new_upload.name.rsplit(".", 1)[0] if new_upload is not None else f"Scene #{len(items) + 1}"
            )
            if new_upload is not None:
                raw_img = new_upload.getvalue()
                ok, v_msg = vbuilder.validate_image_bytes(raw_img, min_dim=80)
                if not ok:
                    st.error(v_msg)
                    return
                src_status = f"Custom Upload ({v_msg})"
                focus_pt = vbuilder.detect_subject_focus(raw_img)
            else:
                raw_img = _make_blank_slate_bytes(clean_lbl, accent=accent_color)
                src_status = "Generated Slate Card"
                focus_pt = (0.5, 0.35)

            new_clip = vbuilder.SceneClip(
                label=clean_lbl,
                subtitle=(new_sub or "").strip(),
                side=new_side,
                status=src_status,
                image=raw_img,
                sig=vbuilder.compute_image_signature(raw_img),
                selected=True,
                duration_weight=1.0,
                motion=new_motion,
                transition=new_trans,
                zoom_focus=focus_pt,
            )
            items.append(new_clip.to_dict())
            project.items = items
            project.sync_sides()
            plan.clear()
            plan.update(project.to_dict())
            on_mutated()
            st.rerun()

    with st.expander("🎬 Callouts, Finale Banner & Cinema Post-FX", expanded=False):
        fx1, fx2 = st.columns(2)
        with fx1:
            en_mid = st.checkbox(
                "Enable Mid-Video Callout Card",
                value=bool(project.enable_mid_callout),
                key=f"pro_en_mid_{nonce}",
            )
            ov_main = st.text_input(
                "Callout Headline",
                value=project.overlay_text,
                key=f"pro_ov_main_{nonce}",
            )
            ov_sub = st.text_input(
                "Callout Subtext",
                value=project.callout_subtext,
                key=f"pro_ov_sub_{nonce}",
            )
        with fx2:
            en_fin = st.checkbox(
                "Enable Closing Finale Banner",
                value=bool(project.enable_finale_banner),
                key=f"pro_en_fin_{nonce}",
            )
            fin_cta = st.text_input(
                "Finale Call-To-Action",
                value=project.finale_cta,
                key=f"pro_fin_cta_{nonce}",
            )
            vig_val = st.slider(
                "Edge Vignette",
                min_value=0.0,
                max_value=0.65,
                value=float(project.vignette_strength),
                step=0.05,
                key=f"pro_vig_{nonce}",
            )

        grain_val = st.slider(
            " subtle Film Grain",
            min_value=0.0,
            max_value=0.10,
            value=float(project.grain_strength),
            step=0.01,
            key=f"pro_grain_{nonce}",
        )

        if (
            en_mid != project.enable_mid_callout
            or ov_main != project.overlay_text
            or ov_sub != project.callout_subtext
            or en_fin != project.enable_finale_banner
            or fin_cta != project.finale_cta
            or abs(vig_val - project.vignette_strength) > 1e-4
            or abs(grain_val - project.grain_strength) > 1e-4
        ):
            project.enable_mid_callout = en_mid
            project.overlay_text = ov_main
            project.callout_subtext = ov_sub
            project.enable_finale_banner = en_fin
            project.finale_cta = fin_cta
            project.vignette_strength = vig_val
            project.grain_strength = grain_val
            plan.clear()
            plan.update(project.to_dict())
            on_mutated()

    selected_total = sum(1 for x in items if x.get("selected", True))
    st.subheader(f"Pro Scene & Timeline Inspector ({selected_total} Active / {len(items)} Total)")

    bulk_c1, bulk_c2, bulk_c3, bulk_c4, bulk_c5 = st.columns([0.85, 0.95, 1.0, 1.15, 1.25])
    with bulk_c1:
        if st.button("Select All", use_container_width=True, key=f"pro_sel_all_{nonce}"):
            for it in items:
                it["selected"] = True
            on_mutated()
            st.rerun()
    with bulk_c2:
        if st.button(f"Top {images_per_side}", use_container_width=True, key=f"pro_top_n_{nonce}"):
            if active_mode == "Versus Split":
                l_seen, r_seen = 0, 0
                for it in items:
                    if it.get("side") == "Left":
                        it["selected"] = l_seen < int(images_per_side)
                        l_seen += 1
                    else:
                        it["selected"] = r_seen < int(images_per_side)
                        r_seen += 1
            else:
                for idx_i, it in enumerate(items):
                    it["selected"] = idx_i < int(images_per_side)
            on_mutated()
            st.rerun()
    with bulk_c3:
        if st.button(
            "Auto-Balance",
            use_container_width=True,
            disabled=(active_mode != "Versus Split"),
            key=f"pro_balance_{nonce}",
        ):
            cap = int(images_per_side)
            l_list = [x for x in items if x.get("side") == "Left"]
            r_list = [x for x in items if x.get("side") == "Right"]
            if len(l_list) > cap:
                for extra in l_list[cap:]:
                    extra["side"] = "Right"
            if len(r_list) > cap:
                for extra in r_list[cap:]:
                    extra["side"] = "Left"
            project.items = items
            project.sync_sides()
            plan.clear()
            plan.update(project.to_dict())
            on_mutated()
            st.rerun()
    with bulk_c4:
        side_filter = st.selectbox(
            "Track Filter",
            options=["All", "Left", "Right"] if active_mode == "Versus Split" else ["All", "Main"],
            index=0,
            key=f"pro_track_filter_{nonce}",
        )
    with bulk_c5:
        search_q = st.text_input(
            "Search Scene",
            placeholder="Filter by headline...",
            key=f"pro_search_q_{nonce}",
        )

    batch_m1, batch_m2, batch_m3 = st.columns([1.3, 1.3, 1.0])
    with batch_m1:
        batch_motion = st.selectbox(
            "Apply Motion to All Clips",
            options=["— Keep Individual —"] + vbuilder.MOTION_STYLES,
            index=0,
            key=f"pro_batch_motion_{nonce}",
        )
    with batch_m2:
        batch_trans = st.selectbox(
            "Apply Transition to All Clips",
            options=["— Keep Individual —"] + vbuilder.TRANSITION_STYLES,
            index=0,
            key=f"pro_batch_trans_{nonce}",
        )
    with batch_m3:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("Apply Batch", use_container_width=True, key=f"pro_apply_batch_{nonce}"):
            for raw_it in items:
                c_obj = vbuilder.SceneClip.from_dict(raw_it)
                if batch_motion != "— Keep Individual —":
                    c_obj.motion = batch_motion
                if batch_trans != "— Keep Individual —":
                    c_obj.transition = batch_trans
                raw_it.clear()
                raw_it.update(c_obj.to_dict())
            project.items = items
            project.sync_sides()
            plan.clear()
            plan.update(project.to_dict())
            on_mutated()
            st.rerun()

    filtered_indexed: list[tuple[int, dict[str, Any]]] = []
    for orig_idx, it in enumerate(items):
        if side_filter != "All" and it.get("side") != side_filter:
            continue
        if search_q.strip() and search_q.strip().lower() not in str(it.get("label") or "").lower():
            continue
        filtered_indexed.append((orig_idx, it))

    cols = st.columns(3)
    removed_idx: int | None = None
    duplicated_idx: int | None = None
    swapped_idx: int | None = None
    move_pair: tuple[int, int] | None = None

    for disp_pos, (orig_idx, raw_item) in enumerate(filtered_indexed):
        clip = vbuilder.SceneClip.from_dict(raw_item)
        with cols[disp_pos % 3]:
            st.image(
                clip.image,
                caption=f"#{orig_idx + 1} • {clip.label} [{clip.side}]",
                use_container_width=True,
            )

            edited_cap = st.text_input(
                "Headline",
                value=clip.label,
                key=f"pro_cap_{nonce}_{orig_idx}",
                label_visibility="collapsed",
            )
            edited_sub = st.text_input(
                "Subtitle",
                value=clip.subtitle,
                placeholder="Optional sub-caption...",
                key=f"pro_sub_{nonce}_{orig_idx}",
                label_visibility="collapsed",
            )

            c_m1, c_m2 = st.columns(2)
            with c_m1:
                edited_motion = st.selectbox(
                    "Motion",
                    options=vbuilder.MOTION_STYLES,
                    index=(
                        vbuilder.MOTION_STYLES.index(clip.motion)
                        if clip.motion in vbuilder.MOTION_STYLES
                        else 0
                    ),
                    key=f"pro_motion_{nonce}_{orig_idx}",
                    label_visibility="collapsed",
                )
            with c_m2:
                edited_trans = st.selectbox(
                    "Transition",
                    options=vbuilder.TRANSITION_STYLES,
                    index=(
                        vbuilder.TRANSITION_STYLES.index(clip.transition)
                        if clip.transition in vbuilder.TRANSITION_STYLES
                        else 0
                    ),
                    key=f"pro_trans_{nonce}_{orig_idx}",
                    label_visibility="collapsed",
                )

            edited_weight = st.slider(
                f"Duration Weight ({clip.duration_weight:.2f}x)",
                min_value=0.25,
                max_value=3.0,
                value=float(clip.duration_weight),
                step=0.25,
                key=f"pro_weight_{nonce}_{orig_idx}",
            )

            with st.expander("Focus & Color Override"):
                fx_c1, fx_c2 = st.columns(2)
                with fx_c1:
                    fx_x = st.slider(
                        "Focus X",
                        min_value=0.1,
                        max_value=0.9,
                        value=float(clip.zoom_focus[0]),
                        step=0.05,
                        key=f"pro_fx_{nonce}_{orig_idx}",
                    )
                with fx_c2:
                    fx_y = st.slider(
                        "Focus Y",
                        min_value=0.1,
                        max_value=0.9,
                        value=float(clip.zoom_focus[1]),
                        step=0.05,
                        key=f"pro_fy_{nonce}_{orig_idx}",
                    )
                ov_opts = ["Inherit"] + vbuilder.VISUAL_FILTERS
                edited_flt = st.selectbox(
                    "Clip Filter",
                    options=ov_opts,
                    index=ov_opts.index(clip.filter_override) if clip.filter_override in ov_opts else 0,
                    key=f"pro_flt_{nonce}_{orig_idx}",
                )

            checked = st.checkbox(
                "Include in Final Render",
                value=bool(clip.selected),
                key=f"pro_sel_{nonce}_{orig_idx}",
            )

            changed = (
                edited_cap != clip.label
                or edited_sub != clip.subtitle
                or edited_motion != clip.motion
                or edited_trans != clip.transition
                or abs(edited_weight - clip.duration_weight) > 1e-4
                or abs(fx_x - clip.zoom_focus[0]) > 1e-4
                or abs(fx_y - clip.zoom_focus[1]) > 1e-4
                or edited_flt != clip.filter_override
                or checked != clip.selected
            )
            if changed:
                clip.label = edited_cap
                clip.subtitle = edited_sub
                clip.motion = edited_motion
                clip.transition = edited_trans
                clip.duration_weight = edited_weight
                clip.zoom_focus = (fx_x, fx_y)
                clip.filter_override = edited_flt
                clip.selected = checked
                raw_item.clear()
                raw_item.update(clip.to_dict())
                on_mutated()

            st.caption(f"✅ {clip.status}")

            replacement = st.file_uploader(
                f"Replace Clip #{orig_idx + 1}",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"pro_rep_{nonce}_{orig_idx}",
                label_visibility="collapsed",
            )
            if replacement is not None:
                raw_rep = replacement.getvalue()
                ok_r, msg_r = vbuilder.validate_image_bytes(raw_rep, min_dim=80)
                if ok_r:
                    clip.image = raw_rep
                    clip.sig = vbuilder.compute_image_signature(raw_rep)
                    clip.selected = True
                    clip.zoom_focus = vbuilder.detect_subject_focus(raw_rep)
                    clip.status = f"Replaced ({msg_r})"
                    raw_item.clear()
                    raw_item.update(clip.to_dict())
                    on_mutated()
                    st.rerun()
                else:
                    st.warning(msg_r)

            m1, m2, m3 = st.columns(3)
            with m1:
                if st.button(
                    "↑ Up",
                    key=f"pro_up_{nonce}_{orig_idx}",
                    disabled=(orig_idx == 0),
                    use_container_width=True,
                ):
                    move_pair = (orig_idx, orig_idx - 1)
            with m2:
                if st.button(
                    "↓ Down",
                    key=f"pro_dn_{nonce}_{orig_idx}",
                    disabled=(orig_idx >= len(items) - 1),
                    use_container_width=True,
                ):
                    move_pair = (orig_idx, orig_idx + 1)
            with m3:
                if st.button(
                    "Clone",
                    key=f"pro_dup_{nonce}_{orig_idx}",
                    use_container_width=True,
                ):
                    duplicated_idx = orig_idx

            b1, b2 = st.columns(2)
            with b1:
                if active_mode == "Versus Split":
                    target_side = "Right" if clip.side == "Left" else "Left"
                    if st.button(
                        f"→ {target_side}",
                        key=f"pro_side_{nonce}_{orig_idx}",
                        use_container_width=True,
                    ):
                        swapped_idx = orig_idx
                else:
                    st.markdown("<div style='height:38px'></div>", unsafe_allow_html=True)
            with b2:
                if st.button(
                    "Remove",
                    key=f"pro_rm_{nonce}_{orig_idx}",
                    use_container_width=True,
                ):
                    removed_idx = orig_idx

    mutated_order = False
    if move_pair is not None:
        a, b = move_pair
        items[a], items[b] = items[b], items[a]
        mutated_order = True
    elif duplicated_idx is not None and 0 <= duplicated_idx < len(items):
        orig_clip = vbuilder.SceneClip.from_dict(items[duplicated_idx])
        cloned = vbuilder.SceneClip(
            label=f"{orig_clip.label} (Copy)",
            subtitle=orig_clip.subtitle,
            side=orig_clip.side,
            status=f"Cloned • {orig_clip.status}",
            image=orig_clip.image,
            sig=orig_clip.sig,
            selected=True,
            duration_weight=orig_clip.duration_weight,
            motion=orig_clip.motion,
            transition=orig_clip.transition,
            zoom_focus=orig_clip.zoom_focus,
            filter_override=orig_clip.filter_override,
        )
        items.insert(duplicated_idx + 1, cloned.to_dict())
        mutated_order = True
    elif swapped_idx is not None and 0 <= swapped_idx < len(items):
        cur_s = items[swapped_idx].get("side", "Left")
        items[swapped_idx]["side"] = "Right" if cur_s == "Left" else "Left"
        mutated_order = True
    elif removed_idx is not None and 0 <= removed_idx < len(items):
        items.pop(removed_idx)
        mutated_order = True

    if mutated_order:
        project.items = items
        project.sync_sides()
        plan.clear()
        plan.update(project.to_dict())
        on_mutated()
        st.rerun()