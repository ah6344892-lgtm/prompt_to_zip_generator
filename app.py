from io import BytesIO
import zipfile
from typing import Any

from PIL import Image
import streamlit as st

import prompt_to_zip as core

# ==============================================================================
# 1. DEMO & PRESET SCRIPTS
# ==============================================================================
FALLBACK_DEMO_PROMPT = """Use web search and Python to source and download authentic, high-resolution real-world photographs for the South America All-Stars football comparison pack. Enforce strict quality and authenticity standards: real photographs only (zero AI-generated visuals, collages, watermarks, or duplicate images). Confirm that every player portrait is sharp, unmistakable, and framed as a clean front-facing close-up or bust/chest-up shot.

Set up a clean working directory, save each asset under its exact required filename, validate file integrity and non-zero size, and bundle all 11 files into `Right_South_America_All_Stars.zip`:

- `rght.png`: Clean, high-clarity official South America / CONMEBOL football emblem or logo on a clear background.
- `rght (1).jpg`: Lionel Messi — authentic front-facing close-up or bust portrait.
- `rght (2).jpg`: Vinícius Júnior — authentic front-facing close-up or bust portrait.
- `rght (3).jpg`: Neymar Jr — authentic front-facing close-up or bust portrait.
- `rght (4).jpg`: Lautaro Martínez — authentic front-facing close-up or bust portrait.
- `rght (5).jpg`: Federico Valverde — authentic front-facing close-up or bust portrait.
- `rght (6).jpg`: Alisson Becker — authentic front-facing close-up or bust portrait.
- `rght (7).jpg`: Julián Álvarez — authentic front-facing close-up or bust portrait.
- `rght (8).jpg`: Rodrygo — authentic front-facing close-up or bust portrait.
- `rght (9).jpg`: Enzo Fernández — authentic front-facing close-up or bust portrait.
- `rght (10).jpg`: Emiliano Martínez — authentic front-facing close-up or bust portrait.

Perform a final check of all 11 filenames (`rght.png` and `rght (1).jpg` through `rght (10).jpg`), verify 100% identity accuracy with zero duplicates, and deliver `Right_South_America_All_Stars.zip` for download."""

QUICK_6_PLAYER_TEMPLATE = """Generate `Left_Europe_Clash.zip` with `lft.png` (Official UEFA European football emblem) and 6 players:
1. Cristiano Ronaldo
2. Kylian Mbappe
3. Erling Haaland
4. Jude Bellingham
5. Kevin De Bruyne
6. Rodri"""

THEMES: dict[str, dict[str, str]] = {
    "Simple Clean": {
        "mode": "simple",
        "bg_main": "linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(241, 245, 249, 0.96) 100%)",
        "orb_1": "rgba(226, 232, 240, 0.25)",
        "orb_2": "rgba(203, 213, 225, 0.22)",
        "orb_3": "rgba(226, 232, 240, 0.20)",
        "card_bg": "linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(255, 255, 255, 0.86))",
        "card_border": "rgba(148, 163, 184, 0.42)",
        "field_bg": "linear-gradient(180deg, rgba(255, 255, 255, 0.95), rgba(248, 250, 252, 0.90))",
        "field_border": "rgba(100, 116, 139, 0.36)",
        "menu_bg": "linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(248, 250, 252, 0.96))",
        "hover_bg": "linear-gradient(90deg, rgba(226, 232, 240, 0.72), rgba(241, 245, 249, 0.72))",
        "ink_strong": "rgba(15, 23, 42, 0.96)",
        "ink_soft": "rgba(51, 65, 85, 0.88)",
        "placeholder_ink": "rgba(100, 116, 139, 0.78)",
        "accent_grad_a": "linear-gradient(135deg, rgba(30, 41, 59, 0.92), rgba(51, 65, 85, 0.92))",
        "accent_grad_b": "linear-gradient(135deg, rgba(15, 23, 42, 0.95), rgba(30, 41, 59, 0.95))",
        "btn_primary_ink": "rgba(255, 255, 255, 0.98)",
        "btn_secondary_bg": "linear-gradient(180deg, rgba(255, 255, 255, 0.94), rgba(241, 245, 249, 0.88))",
        "btn_secondary_ink": "rgba(15, 23, 42, 0.95)",
        "chip_bg": "linear-gradient(135deg, rgba(226, 232, 240, 0.82), rgba(241, 245, 249, 0.82))",
        "chip_ink": "rgba(15, 23, 42, 0.95)",
        "anim_dur": "0s",
    },
    "iPhone White Glass": {
        "mode": "glass",
        "bg_main": (
            "radial-gradient(860px circle at 10% 10%, rgba(125, 211, 252, 0.42), transparent 62%), "
            "radial-gradient(820px circle at 90% 14%, rgba(196, 181, 253, 0.38), transparent 64%), "
            "radial-gradient(900px circle at 50% 95%, rgba(167, 243, 208, 0.34), transparent 66%), "
            "linear-gradient(135deg, rgba(255, 255, 255, 0.88), rgba(241, 245, 249, 0.82), rgba(226, 232, 240, 0.86))"
        ),
        "orb_1": "rgba(125, 211, 252, 0.42)",
        "orb_2": "rgba(196, 181, 253, 0.38)",
        "orb_3": "rgba(167, 243, 208, 0.34)",
        "card_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.74), rgba(255, 255, 255, 0.50))",
        "card_border": "rgba(255, 255, 255, 0.86)",
        "field_bg": "linear-gradient(160deg, rgba(255, 255, 255, 0.82), rgba(248, 250, 252, 0.66))",
        "field_border": "rgba(255, 255, 255, 0.88)",
        "menu_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.95), rgba(241, 245, 249, 0.92))",
        "hover_bg": "linear-gradient(135deg, rgba(14, 165, 233, 0.18), rgba(99, 102, 241, 0.18))",
        "ink_strong": "rgba(15, 23, 42, 0.96)",
        "ink_soft": "rgba(30, 41, 59, 0.86)",
        "placeholder_ink": "rgba(71, 85, 105, 0.74)",
        "accent_grad_a": "linear-gradient(135deg, rgba(2, 132, 199, 0.90), rgba(79, 70, 229, 0.90))",
        "accent_grad_b": "linear-gradient(135deg, rgba(3, 105, 161, 0.94), rgba(67, 56, 202, 0.94))",
        "btn_primary_ink": "rgba(255, 255, 255, 0.99)",
        "btn_secondary_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.82), rgba(241, 245, 249, 0.62))",
        "btn_secondary_ink": "rgba(15, 23, 42, 0.96)",
        "chip_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.82), rgba(224, 242, 254, 0.72))",
        "chip_ink": "rgba(15, 23, 42, 0.96)",
        "anim_dur": "18s",
    },
    "Prismatic Pearl Glass": {
        "mode": "glass",
        "bg_main": (
            "radial-gradient(860px circle at 10% 10%, rgba(244, 114, 182, 0.34), transparent 62%), "
            "radial-gradient(820px circle at 90% 14%, rgba(56, 189, 248, 0.36), transparent 64%), "
            "radial-gradient(900px circle at 50% 95%, rgba(253, 224, 71, 0.28), transparent 66%), "
            "linear-gradient(135deg, rgba(255, 250, 252, 0.88), rgba(244, 247, 254, 0.82), rgba(232, 238, 250, 0.86))"
        ),
        "orb_1": "rgba(244, 114, 182, 0.34)",
        "orb_2": "rgba(56, 189, 248, 0.36)",
        "orb_3": "rgba(253, 224, 71, 0.28)",
        "card_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.74), rgba(255, 255, 255, 0.50))",
        "card_border": "rgba(255, 255, 255, 0.86)",
        "field_bg": "linear-gradient(160deg, rgba(255, 255, 255, 0.84), rgba(253, 242, 248, 0.68))",
        "field_border": "rgba(255, 255, 255, 0.88)",
        "menu_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.95), rgba(253, 242, 248, 0.92))",
        "hover_bg": "linear-gradient(135deg, rgba(236, 72, 153, 0.16), rgba(59, 130, 246, 0.16))",
        "ink_strong": "rgba(15, 23, 42, 0.96)",
        "ink_soft": "rgba(30, 41, 59, 0.86)",
        "placeholder_ink": "rgba(71, 85, 105, 0.74)",
        "accent_grad_a": "linear-gradient(135deg, rgba(190, 24, 93, 0.90), rgba(37, 99, 235, 0.90))",
        "accent_grad_b": "linear-gradient(135deg, rgba(157, 23, 77, 0.94), rgba(29, 78, 216, 0.94))",
        "btn_primary_ink": "rgba(255, 255, 255, 0.99)",
        "btn_secondary_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.84), rgba(252, 231, 243, 0.62))",
        "btn_secondary_ink": "rgba(15, 23, 42, 0.96)",
        "chip_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.84), rgba(252, 231, 243, 0.72))",
        "chip_ink": "rgba(15, 23, 42, 0.96)",
        "anim_dur": "18s",
    },
    "Aqua Frosted Glass": {
        "mode": "glass",
        "bg_main": (
            "radial-gradient(860px circle at 10% 10%, rgba(45, 212, 191, 0.36), transparent 62%), "
            "radial-gradient(820px circle at 90% 14%, rgba(56, 189, 248, 0.38), transparent 64%), "
            "radial-gradient(900px circle at 50% 95%, rgba(165, 243, 252, 0.36), transparent 66%), "
            "linear-gradient(135deg, rgba(248, 253, 255, 0.88), rgba(236, 250, 252, 0.82), rgba(220, 244, 248, 0.86))"
        ),
        "orb_1": "rgba(45, 212, 191, 0.36)",
        "orb_2": "rgba(56, 189, 248, 0.38)",
        "orb_3": "rgba(165, 243, 252, 0.36)",
        "card_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.74), rgba(255, 255, 255, 0.50))",
        "card_border": "rgba(255, 255, 255, 0.86)",
        "field_bg": "linear-gradient(160deg, rgba(255, 255, 255, 0.84), rgba(236, 253, 245, 0.66))",
        "field_border": "rgba(255, 255, 255, 0.88)",
        "menu_bg": "linear-gradient(145deg, rgba(255, 255, 255, 0.95), rgba(240, 253, 250, 0.92))",
        "hover_bg": "linear-gradient(135deg, rgba(13, 148, 136, 0.16), rgba(2, 132, 199, 0.16))",
        "ink_strong": "rgba(15, 23, 42, 0.96)",
        "ink_soft": "rgba(30, 41, 59, 0.86)",
        "placeholder_ink": "rgba(71, 85, 105, 0.74)",
        "accent_grad_a": "linear-gradient(135deg, rgba(15, 118, 110, 0.92), rgba(3, 105, 161, 0.92))",
        "accent_grad_b": "linear-gradient(135deg, rgba(17, 94, 89, 0.95), rgba(7, 89, 133, 0.95))",
        "btn_primary_ink": "rgba(255, 255, 255, 0.99)",
        "btn_secondary_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.84), rgba(204, 251, 241, 0.62))",
        "btn_secondary_ink": "rgba(15, 23, 42, 0.96)",
        "chip_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.84), rgba(204, 251, 241, 0.72))",
        "chip_ink": "rgba(15, 23, 42, 0.96)",
        "anim_dur": "18s",
    },
}


# ==============================================================================
# 2. PAGE CONFIG & SESSION STATE
# ==============================================================================
st.set_page_config(
    page_title="AI Asset Pack Studio",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "AI Asset Pack Studio",
    },
)

if "prompt_input" not in st.session_state:
    st.session_state.prompt_input = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "demo_notice" not in st.session_state:
    st.session_state.demo_notice = ""
if "selected_theme" not in st.session_state:
    st.session_state.selected_theme = "Simple Clean"
if "blur_px" not in st.session_state:
    st.session_state.blur_px = 24
if "focused_asset" not in st.session_state:
    st.session_state.focused_asset = None
if "gallery_cols" not in st.session_state:
    st.session_state.gallery_cols = 4
if "status_filter" not in st.session_state:
    st.session_state.status_filter = "All Assets"
if "size_option_state" not in st.session_state:
    st.session_state.size_option_state = list(core.SIZE_PRESETS.keys())[0]
if "fit_mode_state" not in st.session_state:
    st.session_state.fit_mode_state = "Smart Cover Crop"


def get_demo_prompt_from_file() -> tuple[str, str]:
    prompt_file = core.BASE_FOLDER / "prompt.txt"
    if prompt_file.exists():
        try:
            content = prompt_file.read_text(encoding="utf-8").strip()
            if content:
                return content, "Loaded demo script from prompt.txt"
        except Exception:
            pass
    return FALLBACK_DEMO_PROMPT, "Loaded built-in demo script (prompt.txt not found or empty)"


def _load_demo_file_cb():
    content, notice = get_demo_prompt_from_file()
    st.session_state.prompt_input = content
    st.session_state.demo_notice = notice
    st.session_state.focused_asset = None


def _load_6p_template_cb():
    st.session_state.prompt_input = QUICK_6_PLAYER_TEMPLATE
    st.session_state.demo_notice = "Loaded 6-player quick clash preset"
    st.session_state.focused_asset = None


def _clear_workspace_cb():
    st.session_state.prompt_input = ""
    st.session_state.demo_notice = ""
    st.session_state.focused_asset = None


def _inspect_image_meta(img_bytes: bytes) -> str:
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            w, h = im.size
            kb = len(img_bytes) / 1024.0
            return f"{w}×{h}px • {kb:.1f} KB"
    except Exception:
        return f"{len(img_bytes) / 1024.0:.1f} KB"


def _format_bytes_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    return f"{size_bytes / 1024.0:.1f} KB"


def _reformat_existing_result(
    result_data: dict[str, Any],
    new_size_option: str,
    new_fit_mode: str,
) -> dict[str, Any]:
    """Re-applies Resolution & Framing Style to already downloaded images and rebuilds the ZIP."""
    raw_items: list[tuple[str, bytes, bool]] | None = result_data.get("_raw_sources")
    if not raw_items:
        return result_data

    updated_previews: list[tuple[str, bytes]] = []
    updated_assets: list[dict[str, Any]] = []
    asset_map = {item["filename"]: dict(item) for item in result_data.get("assets", [])}
    zip_buf = BytesIO()

    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, raw_bytes, is_logo in raw_items:
            with Image.open(BytesIO(raw_bytes)) as src_img:
                sized = core.apply_size_option(
                    src_img,
                    size_option=new_size_option,
                    fit_mode=new_fit_mode,
                    is_logo=is_logo,
                )
                out_buf = BytesIO()
                if is_logo or fname.lower().endswith(".png"):
                    rgba = sized.convert("RGBA") if sized.mode not in ("RGB", "RGBA") else sized
                    rgba.save(out_buf, format="PNG", optimize=False)
                else:
                    rgb = sized.convert("RGB")
                    rgb.save(out_buf, format="JPEG", quality=92, optimize=False)
                final_bytes = out_buf.getvalue()

            zf.writestr(fname, final_bytes)
            updated_previews.append((fname, final_bytes))

            if fname in asset_map:
                asset_map[fname]["dimensions"] = f"{sized.width}x{sized.height}"
                updated_assets.append(asset_map[fname])

    cloned = dict(result_data)
    cloned["zip_bytes"] = zip_buf.getvalue()
    cloned["previews"] = updated_previews
    cloned["file_count"] = len(updated_previews)
    if updated_assets:
        cloned["assets"] = updated_assets
    cloned["active_size_option"] = new_size_option
    cloned["active_fit_mode"] = new_fit_mode
    return cloned


def _attach_raw_sources(result_data: dict[str, Any]) -> dict[str, Any]:
    raw_sources: list[tuple[str, bytes, bool]] = []
    for fname, img_bytes in result_data.get("previews", []):
        is_logo = fname.lower().endswith(".png")
        raw_sources.append((fname, img_bytes, is_logo))
    result_data["_raw_sources"] = raw_sources
    result_data["active_size_option"] = st.session_state.size_option_state
    result_data["active_fit_mode"] = st.session_state.fit_mode_state
    return result_data


# ==============================================================================
# 3. READABLE MULTI-THEME STYLESHEET (SIMPLE DEFAULT + GLASS THEMES)
# ==============================================================================
def inject_theme_css(theme_name: str, blur_px: int):
    t = THEMES.get(theme_name, THEMES["Simple Clean"])
    is_simple = t.get("mode") == "simple"
    orb_display = "none" if is_simple else "block"
    effective_blur = 10 if is_simple else blur_px

    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

            :root {{
                --glass-blur: {effective_blur}px;
                --ink-strong: {t["ink_strong"]};
                --ink-soft: {t["ink_soft"]};
                --placeholder-ink: {t["placeholder_ink"]};
                --card-bg: {t["card_bg"]};
                --card-border: {t["card_border"]};
                --field-bg: {t["field_bg"]};
                --field-border: {t["field_border"]};
                --menu-bg: {t["menu_bg"]};
                --hover-bg: {t["hover_bg"]};
                --accent-grad-a: {t["accent_grad_a"]};
                --accent-grad-b: {t["accent_grad_b"]};
                --btn-primary-ink: {t["btn_primary_ink"]};
                --btn-secondary-bg: {t["btn_secondary_bg"]};
                --btn-secondary-ink: {t["btn_secondary_ink"]};
                --chip-bg: {t["chip_bg"]};
                --chip-ink: {t["chip_ink"]};
            }}

            @keyframes floatOrbA {{
                0%, 100% {{ transform: translate3d(0px, 0px, 0px) scale(1); }}
                50% {{ transform: translate3d(32px, 20px, 0px) scale(1.05); }}
            }}

            @keyframes floatOrbB {{
                0%, 100% {{ transform: translate3d(0px, 0px, 0px) scale(1); }}
                50% {{ transform: translate3d(-28px, 24px, 0px) scale(1.04); }}
            }}

            @keyframes glassSheen {{
                0% {{ background-position: 0% 50%; }}
                50% {{ background-position: 100% 50%; }}
                100% {{ background-position: 0% 50%; }}
            }}

            html, body, [class*="css"] {{
                font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
                -webkit-font-smoothing: antialiased;
                color: var(--ink-strong);
            }}

            /* Explicit readable typography across all Streamlit text elements */
            .stApp p,
            .stApp span,
            .stApp label,
            .stApp div,
            .stMarkdown,
            .stCaption {{
                color: inherit;
            }}

            #MainMenu,
            footer,
            [data-testid="stToolbar"],
            [data-testid="stStatusWidget"],
            [data-testid="stDecoration"],
            [data-testid="collapsedControl"],
            .stDeployButton,
            ._profileContainer_gzau3_53,
            ._viewerBadge_nim44_23 {{
                display: none !important;
                visibility: hidden !important;
            }}

            header[data-testid="stHeader"] {{
                background: transparent !important;
                height: 0px !important;
            }}

            .stApp {{
                background: {t["bg_main"]};
                background-size: 150% 150%;
                animation: glassSheen {t["anim_dur"]} ease-in-out infinite;
                color: var(--ink-strong);
            }}

            .stApp::before,
            .stApp::after {{
                display: {orb_display};
                content: "";
                position: fixed;
                border-radius: 999px;
                pointer-events: none;
                z-index: 0;
                filter: blur(66px);
            }}

            .stApp::before {{
                width: 320px;
                height: 320px;
                top: 8%;
                left: 6%;
                background: linear-gradient(135deg, {t["orb_1"]}, rgba(255, 255, 255, 0.35));
                animation: floatOrbA 15s ease-in-out infinite;
            }}

            .stApp::after {{
                width: 360px;
                height: 360px;
                bottom: 10%;
                right: 6%;
                background: linear-gradient(135deg, {t["orb_2"]}, {t["orb_3"]});
                animation: floatOrbB 17s ease-in-out infinite;
            }}

            .block-container {{
                position: relative;
                z-index: 1;
                padding-top: 1.25rem;
                padding-bottom: 4.5rem;
                max-width: 1200px;
            }}

            /* Top Pill */
            .island-wrap {{
                display: flex;
                justify-content: center;
                margin-bottom: 14px;
            }}

            .dynamic-island {{
                display: inline-flex;
                align-items: center;
                gap: 10px;
                padding: 7px 18px;
                border-radius: 999px;
                background: var(--card-bg);
                border: 1px solid var(--card-border);
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
                backdrop-filter: blur(var(--glass-blur)) saturate(160%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(160%);
            }}

            .status-dot {{
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: linear-gradient(135deg, rgba(16, 185, 129, 0.95), rgba(5, 150, 105, 0.95));
            }}

            .island-brand {{
                font-size: 0.80rem;
                font-weight: 700;
                color: var(--ink-strong);
            }}

            .island-badge {{
                font-size: 0.71rem;
                font-weight: 600;
                color: var(--chip-ink);
                background: var(--chip-bg);
                border: 1px solid var(--card-border);
                padding: 2px 10px;
                border-radius: 999px;
            }}

            /* Hero Section */
            .hero-wrap {{
                text-align: center;
                padding: 0 12px 16px 12px;
            }}

            .hero-title {{
                font-size: 2.35rem !important;
                font-weight: 800 !important;
                letter-spacing: -0.03em;
                line-height: 1.12;
                margin: 0 0 8px 0 !important;
                color: var(--ink-strong);
            }}

            .hero-subtitle {{
                font-size: 0.96rem;
                color: var(--ink-soft);
                max-width: 680px;
                margin: 0 auto;
                line-height: 1.55;
            }}

            /* Stepper Pills */
            .stepper-wrap {{
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 10px;
                margin-bottom: 20px;
                flex-wrap: wrap;
            }}

            .step-pill {{
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 6px 14px;
                border-radius: 999px;
                font-size: 0.77rem;
                font-weight: 600;
                border: 1px solid var(--card-border);
                background: var(--card-bg);
                color: var(--ink-soft);
                backdrop-filter: blur(var(--glass-blur));
            }}

            .step-pill.active {{
                border-color: rgba(15, 23, 42, 0.28);
                background: var(--chip-bg);
                color: var(--ink-strong);
                font-weight: 700;
            }}

            .step-num {{
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 18px;
                height: 18px;
                border-radius: 50%;
                font-size: 0.69rem;
                font-weight: 700;
                background: var(--accent-grad-a);
                color: var(--btn-primary-ink);
            }}

            .step-arrow {{
                color: var(--ink-soft);
                font-size: 0.85rem;
            }}

            /* Surface Card */
            .glass-card {{
                background: var(--card-bg);
                border: 1px solid var(--card-border);
                border-radius: 24px;
                padding: 20px 24px;
                margin-bottom: 20px;
                box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
                backdrop-filter: blur(var(--glass-blur)) saturate(160%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(160%);
            }}

            .glass-eyebrow {{
                font-size: 0.73rem;
                font-weight: 800;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                color: var(--ink-strong);
                margin-bottom: 12px;
            }}

            /* Labels */
            .stSelectbox label,
            .stSlider label,
            .stTextArea label {{
                font-size: 0.73rem !important;
                font-weight: 700 !important;
                letter-spacing: 0.06em !important;
                text-transform: uppercase !important;
                color: var(--ink-strong) !important;
                margin-bottom: 6px !important;
            }}

            /* Select Box */
            div[data-baseweb="select"] > div {{
                background: var(--field-bg) !important;
                border: 1px solid var(--field-border) !important;
                border-radius: 14px !important;
                min-height: 44px !important;
                color: var(--ink-strong) !important;
                backdrop-filter: blur(var(--glass-blur)) !important;
            }}

            div[data-baseweb="select"] > div:hover {{
                border-color: rgba(15, 23, 42, 0.42) !important;
            }}

            div[data-baseweb="select"] span,
            div[data-baseweb="select"] div {{
                color: var(--ink-strong) !important;
                font-weight: 600 !important;
                font-size: 0.89rem !important;
            }}

            div[data-baseweb="select"] svg {{
                fill: var(--ink-strong) !important;
            }}

            /* Dropdown Menu */
            div[data-baseweb="popover"] > div,
            div[data-baseweb="menu"],
            ul[role="listbox"] {{
                background: var(--menu_bg) !important;
                border: 1px solid var(--field-border) !important;
                border-radius: 16px !important;
                box-shadow: 0 16px 36px rgba(15, 23, 42, 0.14) !important;
                backdrop-filter: blur(24px) !important;
                padding: 6px !important;
            }}

            li[role="option"] {{
                border-radius: 10px !important;
                color: var(--ink-strong) !important;
                font-size: 0.88rem !important;
                margin: 2px 0 !important;
                padding: 8px 12px !important;
            }}

            li[role="option"]:hover,
            li[role="option"][aria-selected="true"] {{
                background: var(--hover-bg) !important;
                color: var(--ink-strong) !important;
                font-weight: 700 !important;
            }}

            /* Slider */
            div[data-testid="stSlider"] div[data-baseweb="slider"] > div:first-child {{
                background: rgba(100, 116, 139, 0.30) !important;
                height: 6px !important;
                border-radius: 999px !important;
            }}

            div[data-testid="stSlider"] div[role="slider"] {{
                background: var(--accent-grad-a) !important;
                border: 2px solid rgba(255, 255, 255, 0.95) !important;
                width: 18px !important;
                height: 18px !important;
            }}

            div[data-testid="stSlider"] [data-testid="stTickBarMin"],
            div[data-testid="stSlider"] [data-testid="stTickBarMax"],
            div[data-testid="stSlider"] div[data-testid="stThumbValue"] {{
                color: var(--ink-strong) !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 0.74rem !important;
                font-weight: 600 !important;
            }}

            /* Prompt Input Header & TextArea */
            .input-shell-bar {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                background: var(--chip-bg);
                border: 1px solid var(--field-border);
                border-bottom: none;
                border-radius: 16px 16px 0 0;
                padding: 8px 15px;
                font-size: 0.75rem;
            }}

            .input-shell-title {{
                font-weight: 700;
                letter-spacing: 0.05em;
                text-transform: uppercase;
                color: var(--ink-strong);
            }}

            .input-shell-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                color: var(--ink-soft);
                font-weight: 600;
            }}

            .stTextArea textarea {{
                background: var(--field-bg) !important;
                color: var(--ink-strong) !important;
                border: 1px solid var(--field-border) !important;
                border-radius: 0 0 16px 16px !important;
                font-size: 0.92rem !important;
                line-height: 1.62 !important;
                padding: 15px 16px !important;
                backdrop-filter: blur(var(--glass-blur)) !important;
            }}

            .stTextArea textarea:focus {{
                border-color: var(--ink-strong) !important;
            }}

            .stTextArea textarea::placeholder {{
                color: var(--placeholder-ink) !important;
            }}

            /* Live Roster Box */
            .roster-box {{
                background: var(--field-bg);
                border: 1px solid var(--field-border);
                border-radius: 18px;
                padding: 15px 17px;
                min-height: 300px;
                backdrop-filter: blur(var(--glass-blur));
            }}

            .roster-header {{
                font-size: 0.75rem;
                font-weight: 800;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                color: var(--ink-strong);
                margin-bottom: 8px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}

            .roster-submeta {{
                font-size: 0.77rem;
                color: var(--ink-soft);
                margin-bottom: 10px;
            }}

            .roster-item {{
                display: flex;
                align-items: center;
                justify-content: space-between;
                padding: 6px 10px;
                margin-bottom: 6px;
                border-radius: 10px;
                background: var(--chip-bg);
                border: 1px solid var(--card-border);
                font-size: 0.81rem;
                font-weight: 500;
                color: var(--ink-strong);
            }}

            .roster-file {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                font-weight: 700;
                color: var(--ink-strong);
            }}

            .roster-empty {{
                color: var(--ink-soft);
                font-size: 0.84rem;
                line-height: 1.55;
                padding-top: 38px;
                text-align: center;
            }}

            /* Buttons */
            .stButton > button[kind="primary"],
            .stDownloadButton > button[kind="primary"] {{
                background: var(--accent-grad-a) !important;
                color: var(--btn-primary-ink) !important;
                border: 1px solid var(--card-border) !important;
                border-radius: 999px !important;
                padding: 0.62rem 1.5rem !important;
                font-weight: 700 !important;
                transition: transform 0.16s ease, background 0.16s ease !important;
            }}

            .stButton > button[kind="primary"]:hover,
            .stDownloadButton > button[kind="primary"]:hover {{
                background: var(--accent-grad-b) !important;
                color: var(--btn-primary-ink) !important;
                transform: translateY(-1px);
            }}

            .stButton > button[kind="secondary"],
            .stDownloadButton > button[kind="secondary"] {{
                background: var(--btn-secondary-bg) !important;
                color: var(--btn-secondary-ink) !important;
                border: 1px solid var(--field-border) !important;
                border-radius: 999px !important;
                padding: 0.55rem 1.1rem !important;
                font-weight: 600 !important;
                font-size: 0.84rem !important;
                backdrop-filter: blur(var(--glass-blur)) !important;
                transition: transform 0.16s ease, background 0.16s ease !important;
            }}

            .stButton > button[kind="secondary"]:hover,
            .stDownloadButton > button[kind="secondary"]:hover {{
                background: var(--hover-bg) !important;
                color: var(--btn-secondary-ink) !important;
                transform: translateY(-1px);
            }}

            /* Bento Cards */
            .bento-card {{
                background: var(--field-bg);
                border: 1px solid var(--field-border);
                border-radius: 18px;
                padding: 14px 16px;
                backdrop-filter: blur(var(--glass-blur));
            }}

            .bento-k {{
                font-size: 0.70rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.07em;
                color: var(--ink-soft);
            }}

            .bento-v {{
                font-size: 1.08rem;
                font-weight: 800;
                color: var(--ink-strong);
                margin-top: 4px;
                word-break: break-word;
            }}

            /* Tabs */
            .stTabs [data-baseweb="tab-list"] {{
                gap: 8px;
                background: var(--chip-bg);
                padding: 5px;
                border-radius: 999px;
                border: 1px solid var(--field-border);
                width: fit-content;
                margin-bottom: 14px;
            }}

            .stTabs [data-baseweb="tab"] {{
                border-radius: 999px !important;
                padding: 6px 16px !important;
                color: var(--ink-soft) !important;
                font-weight: 600 !important;
                font-size: 0.85rem !important;
            }}

            .stTabs [aria-selected="true"] {{
                background: var(--field-bg) !important;
                color: var(--ink-strong) !important;
                font-weight: 700 !important;
            }}

            .asset-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.73rem;
                font-weight: 600;
                color: var(--ink-soft);
                margin-top: 4px;
                margin-bottom: 8px;
            }}

            [data-testid="stImage"] img {{
                border-radius: 16px !important;
                border: 1px solid var(--field-border) !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_theme_css(st.session_state.selected_theme, st.session_state.blur_px)

# ==============================================================================
# 4. HEADER & STEPPER
# ==============================================================================
tls_tag = "Chrome TLS" if core.HAS_CFFI else "Standard TLS"
cv_tag = "Face AI" if core.HAS_CV2 else "Vision Ready"
has_prompt = bool(st.session_state.prompt_input.strip())
has_result = st.session_state.last_result is not None

st.markdown(
    f"""
    <div class="island-wrap">
        <div class="dynamic-island">
            <span class="status-dot"></span>
            <span class="island-brand">AI Asset Pack Studio</span>
            <span class="island-badge">{st.session_state.selected_theme} • {tls_tag} • {cv_tag}</span>
        </div>
    </div>
    <div class="hero-wrap">
        <h1 class="hero-title">AI Asset Pack Studio</h1>
        <p class="hero-subtitle">Clean default mode with glass themes included, full text readability across every theme, rotating player images, and live resolution & framing updates on gallery images and ZIP exports.</p>
    </div>
    <div class="stepper-wrap">
        <div class="step-pill active"><span class="step-num">1</span> Configure & Prompt</div>
        <span class="step-arrow">→</span>
        <div class="step-pill {'active' if has_prompt else ''}"><span class="step-num">2</span> Verify Roster</div>
        <span class="step-arrow">→</span>
        <div class="step-pill {'active' if has_result else ''}"><span class="step-num">3</span> Export & Inspect</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# 5. WORKSPACE, CONTROLS & LIVE ROSTER
# ==============================================================================
st.markdown('<div class="glass-card">', unsafe_allow_html=True)
st.markdown('<div class="glass-eyebrow">01 • Studio Controls & Prompt Workspace</div>', unsafe_allow_html=True)

cfg1, cfg2, cfg3, cfg4 = st.columns([1.3, 1.15, 1.25, 1.0])
with cfg1:
    st.session_state.size_option_state = st.selectbox(
        "Output Resolution",
        options=list(core.SIZE_PRESETS.keys()),
        index=list(core.SIZE_PRESETS.keys()).index(st.session_state.size_option_state),
    )
with cfg2:
    st.session_state.fit_mode_state = st.selectbox(
        "Framing Style",
        options=["Smart Cover Crop", "Contain / Pad"],
        index=["Smart Cover Crop", "Contain / Pad"].index(st.session_state.fit_mode_state),
    )
with cfg3:
    st.session_state.selected_theme = st.selectbox(
        "Theme Preset",
        options=list(THEMES.keys()),
        index=list(THEMES.keys()).index(st.session_state.selected_theme),
    )
with cfg4:
    st.session_state.blur_px = st.select_slider(
        "Glass Blur",
        options=[16, 24, 32, 40],
        value=st.session_state.blur_px,
    )

st.write("")
left_pane, right_pane = st.columns([1.65, 1.0], gap="large")

with left_pane:
    current_txt = st.session_state.prompt_input
    char_count = len(current_txt)
    line_count = len(current_txt.splitlines()) if current_txt else 0
    st.markdown(
        f"""
        <div class="input-shell-bar">
            <span class="input-shell-title">Prompt Workspace</span>
            <span class="input-shell-meta">{line_count} lines • {char_count} chars</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    prompt_text = st.text_area(
        "Prompt Workspace",
        key="prompt_input",
        height=265,
        label_visibility="collapsed",
        placeholder="Paste your prompt here (starts empty) — or click 'Load Demo File' below...",
    )
    if st.session_state.demo_notice:
        st.caption(f"📄 {st.session_state.demo_notice}")

with right_pane:
    if prompt_text.strip():
        live_parsed: dict[str, Any] = core.parse_master_prompt(prompt_text)
        prefix = live_parsed["prefix"]
        roster_rows = [
            f'<div class="roster-item"><span>🛡️ {live_parsed["logo_query"][:28]}</span><span class="roster-file">{prefix}.png</span></div>'
        ]
        for idx, p_name in enumerate(live_parsed["players"], start=1):
            roster_rows.append(
                f'<div class="roster-item"><span>{idx}. {p_name}</span><span class="roster-file">{prefix} ({idx}).jpg</span></div>'
            )
        st.markdown(
            f"""
            <div class="roster-box">
                <div class="roster-header">
                    <span>Live Roster Blueprint</span>
                    <span class="roster-file">{live_parsed["total_expected"]} Files</span>
                </div>
                <div class="roster-submeta">
                    Archive: <strong>{live_parsed["zip_name"]}</strong> • Side: <strong>{live_parsed["side_label"]}</strong>
                </div>
                <div style="max-height:220px; overflow-y:auto; padding-right:4px;">
                    {"".join(roster_rows)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="roster-box">
                <div class="roster-header">
                    <span>Live Roster Blueprint</span>
                    <span>0 Files</span>
                </div>
                <div class="roster-empty">
                    Paste a prompt on the left or click <strong>Load Demo File</strong> to preview filenames, side prefix, and player count before generating.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.write("")
b1, b2, b3, b4, _ = st.columns([1.45, 1.45, 1.35, 0.90, 1.3])
with b1:
    generate_clicked = st.button("Generate ZIP", type="primary", use_container_width=True)
with b2:
    st.button("Load Demo File", type="secondary", on_click=_load_demo_file_cb, use_container_width=True)
with b3:
    st.button("6-Player Preset", type="secondary", on_click=_load_6p_template_cb, use_container_width=True)
with b4:
    st.button("Clear", type="secondary", on_click=_clear_workspace_cb, use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

# ==============================================================================
# 6. LIVE PROGRESS & RESULTS WORKSPACE
# ==============================================================================
if generate_clicked:
    if not prompt_text.strip():
        st.error("Prompt workspace is empty. Paste a prompt or click Load Demo File.")
    else:
        st.session_state.focused_asset = None
        prog_bar = st.progress(0.0, text="Initializing asset pipeline...")

        def _on_progress(pct: float, label: str):
            prog_bar.progress(pct, text=label)

        built = core.build_zip_bytes(
            prompt_text,
            size_option=st.session_state.size_option_state,
            fit_mode=st.session_state.fit_mode_state,
            progress_callback=_on_progress,
        )
        st.session_state.last_result = _attach_raw_sources(built)
        prog_bar.empty()

result = st.session_state.last_result
if result is not None:
    if (
        result.get("active_size_option") != st.session_state.size_option_state
        or result.get("active_fit_mode") != st.session_state.fit_mode_state
    ):
        result = _reformat_existing_result(
            result,
            st.session_state.size_option_state,
            st.session_state.fit_mode_state,
        )
        st.session_state.last_result = result

    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="glass-eyebrow">02 • Export & Verification Summary</div>', unsafe_allow_html=True)

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(
            f'<div class="bento-card"><div class="bento-k">ZIP Archive</div><div class="bento-v">{result["zip_name"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f'<div class="bento-card"><div class="bento-k">Packaged Files</div><div class="bento-v">{result["file_count"]} / {result["total_expected"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f'<div class="bento-card"><div class="bento-k">Archive Size</div><div class="bento-v">{_format_bytes_size(len(result["zip_bytes"]))}</div></div>',
            unsafe_allow_html=True,
        )
    with m4:
        st.markdown(
            f'<div class="bento-card"><div class="bento-k">Resolution</div><div class="bento-v">{st.session_state.size_option_state.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    dl_col, _ = st.columns([1.7, 3.3])
    with dl_col:
        st.download_button(
            label=f"Download {result['zip_name']}",
            data=result["zip_bytes"],
            file_name=result["zip_name"],
            mime="application/zip",
            type="primary",
            use_container_width=True,
        )

    if result.get("adjustments"):
        st.info("Smart Prompt Adjustments:\n- " + "\n- ".join(result["adjustments"]))

    if result["warnings"]:
        st.warning("Review Suggested:\n- " + "\n- ".join(result["warnings"]))

    st.write("")
    tab_gallery, tab_audit, tab_logs = st.tabs(
        ["Asset Gallery", "Verification Table", "Pipeline Logs"]
    )

    with tab_gallery:
        if result["previews"]:
            preview_map = dict(result["previews"])
            if st.session_state.focused_asset and st.session_state.focused_asset in preview_map:
                f_name = st.session_state.focused_asset
                f_bytes = preview_map[f_name]
                st.markdown(f"**Focused Full-View:** `{f_name}` ({_inspect_image_meta(f_bytes)})")
                fc1, _ = st.columns([1.4, 3.6])
                with fc1:
                    st.image(f_bytes, caption=f_name, use_container_width=True)
                    if st.button("Close Full View", type="secondary", use_container_width=True):
                        st.session_state.focused_asset = None
                        st.rerun()
                st.divider()

            g1, g2, g3, g4 = st.columns([1.35, 1.20, 1.15, 1.25])
            with g1:
                st.session_state.size_option_state = st.selectbox(
                    "Gallery Resolution",
                    options=list(core.SIZE_PRESETS.keys()),
                    index=list(core.SIZE_PRESETS.keys()).index(st.session_state.size_option_state),
                    key="gallery_res_select",
                )
            with g2:
                st.session_state.fit_mode_state = st.selectbox(
                    "Gallery Framing",
                    options=["Smart Cover Crop", "Contain / Pad"],
                    index=["Smart Cover Crop", "Contain / Pad"].index(st.session_state.fit_mode_state),
                    key="gallery_fit_select",
                )
            with g3:
                st.session_state.gallery_cols = st.selectbox(
                    "Grid Density",
                    options=[3, 4, 5],
                    index=[3, 4, 5].index(st.session_state.gallery_cols),
                    format_func=lambda n: f"{n} Columns",
                    key="gallery_cols_select",
                )
            with g4:
                st.session_state.status_filter = st.selectbox(
                    "Filter View",
                    options=["All Assets", "Emblem Only", "Portraits Only"],
                    index=["All Assets", "Emblem Only", "Portraits Only"].index(st.session_state.status_filter),
                    key="gallery_filter_select",
                )

            if (
                result.get("active_size_option") != st.session_state.size_option_state
                or result.get("active_fit_mode") != st.session_state.fit_mode_state
            ):
                result = _reformat_existing_result(
                    result,
                    st.session_state.size_option_state,
                    st.session_state.fit_mode_state,
                )
                st.session_state.last_result = result
                st.rerun()

            filtered_previews = result["previews"]
            if st.session_state.status_filter == "Emblem Only":
                filtered_previews = [p for p in filtered_previews if p[0].lower().endswith(".png")]
            elif st.session_state.status_filter == "Portraits Only":
                filtered_previews = [p for p in filtered_previews if not p[0].lower().endswith(".png")]

            cols = st.columns(st.session_state.gallery_cols)
            for idx, (fname, img_bytes) in enumerate(filtered_previews):
                with cols[idx % st.session_state.gallery_cols]:
                    st.image(img_bytes, caption=fname, use_container_width=True)
                    st.markdown(
                        f'<div class="asset-meta">{_inspect_image_meta(img_bytes)}</div>',
                        unsafe_allow_html=True,
                    )
                    act_a, act_b = st.columns(2)
                    with act_a:
                        if st.button("Inspect", key=f"insp_{idx}_{fname}", type="secondary", use_container_width=True):
                            st.session_state.focused_asset = fname
                            st.rerun()
                    with act_b:
                        mime_type = "image/png" if fname.lower().endswith(".png") else "image/jpeg"
                        st.download_button(
                            label="Save",
                            data=img_bytes,
                            file_name=fname,
                            mime=mime_type,
                            key=f"dl_{idx}_{fname}",
                            type="secondary",
                            use_container_width=True,
                        )
        else:
            st.caption("No preview assets available.")

    with tab_audit:
        if result.get("assets"):
            st.dataframe(result["assets"], use_container_width=True, hide_index=True)
        else:
            st.caption("No asset verification records available.")

    with tab_logs:
        for item in result["logs"]:
            st.write(f"• {item}")

    st.markdown("</div>", unsafe_allow_html=True)