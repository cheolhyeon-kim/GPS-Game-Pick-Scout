"""Game recommendations from your play style, with a character that grows as you play — Streamlit app.

Run:  streamlit run app.py
"""
from __future__ import annotations

import html
import math
import os
import uuid

import pandas as pd

import streamlit as st

from playstyle import config
from playstyle.avatars import avatar_data_uri, avatar_html
from playstyle.engine import Engine, Recommendation
from playstyle.feedback import LOG_PATH, log_event, read_log
from playstyle.persona import KEYS, MIN_SHARE, Persona
from playstyle.steam_api import PrivateProfile, SteamAPIError, get_owned_games, resolve_steamid

st.set_page_config(page_title="GPS: Game Pick Scout", page_icon="🧭", layout="wide")

P = config.PERSONAS
CURRENCY = {"USD": "$", "GBP": "£", "EUR": "€", "KRW": "₩"}

CSS = """
<style>
:root { --ink:#1D1B19; --paper:#FFFDF8; --muted:#6B655B; }
.block-container { padding-top:2.4rem; max-width:1180px; }
[data-testid="stSidebar"][data-collapsed="false"] { min-width:400px; max-width:400px; }
[data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div:first-child { max-height:140px; overflow-y:auto; }
h1.hero { font-size:2.3rem; font-weight:900; letter-spacing:-.03em; margin:0 0 .2rem 0; }
p.lede { color:var(--muted); margin:0 0 1.4rem 0; }
.persona { display:flex; gap:28px; align-items:center; background:var(--paper); border:2.5px solid var(--ink);
  border-radius:22px; box-shadow:6px 6px 0 var(--ink); padding:22px 28px; margin-bottom:1.4rem; }
.persona .who { flex:0 0 200px; text-align:center; }
.persona .kicker { font-size:.78rem; font-weight:700; letter-spacing:.08em; color:var(--muted); }
.persona h2 { font-size:2rem; font-weight:900; letter-spacing:-.02em; margin:.1rem 0 .3rem 0; padding:0; }
.persona p { margin:0 0 .5rem 0; }
.badge { display:inline-block; background:var(--accent); border:2px solid var(--ink); border-radius:99px;
  padding:2px 12px; font-size:.82rem; font-weight:700; margin:0 6px 6px 0; }
.badge.plain { background:#fff; }
.chip.new { background:#C9F2D6; border-color:#1D1B19; font-weight:700; }
.demo-banner { border:2px solid #1D1B19; border-radius:14px; background:#E6F7EC; padding:.7rem 1rem; margin:.2rem 0 1rem; box-shadow:4px 4px 0 #1D1B19; }
.demo-banner b { font-size:1.02rem; }
.bars { display:grid; gap:5px; margin-top:.5rem; }
.bars .row { display:grid; grid-template-columns:92px 1fr 150px; gap:10px; align-items:center; font-size:.84rem; white-space:nowrap; }
.bars .row.top { font-weight:800; }
.bars .track { height:13px; background:#EFE8DA; border:1.5px solid var(--ink); border-radius:99px; }
.bars .fill { height:100%; border-right:1.5px solid var(--ink); border-radius:99px 0 0 99px; }
.bars .num { color:var(--muted); font-variant-numeric:tabular-nums; }
.bars .row.out { opacity:.42; }
.bars .track { position:relative; }
.bars .avg { position:absolute; top:-3px; bottom:-3px; width:0; border-left:2px dashed var(--ink); }
.small { font-size:.82rem; color:var(--muted); }
.loading { text-align:center; padding:40px 0 30px; }
.loading .shadow { filter:brightness(0) opacity(.85); animation:wobble 1.1s ease-in-out infinite; }
.loading .q { font-size:1.9rem; font-weight:900; margin:14px 0 18px; letter-spacing:-.02em; }
.loading .lbar { width:360px; margin:0 auto; height:16px; border:2.5px solid var(--ink); border-radius:99px; background:#EFE8DA; overflow:hidden; }
.loading .lbar div { height:100%; background:#FFD24A; transition:width .4s ease; }
.loading .lstep { margin-top:10px; color:var(--muted); font-weight:600; }
@keyframes wobble { 0%,100% { transform:translateY(0) rotate(-3deg); } 50% { transform:translateY(-10px) rotate(3deg); } }
.reveal { text-align:center; background:var(--paper); border:3px solid var(--ink); border-radius:28px; box-shadow:8px 8px 0 var(--ink);
  padding:26px 30px 22px; max-width:640px; margin:0 auto 18px; position:relative; overflow:hidden; }
.reveal::before { content:""; position:absolute; inset:-40%; background:radial-gradient(circle, color-mix(in srgb, var(--accent) 55%, transparent) 0%, transparent 55%);
  animation:glow 2.4s ease-in-out infinite; z-index:0; }
.reveal > * { position:relative; z-index:1; }
.reveal .kick { font-size:1.15rem; font-weight:800; color:var(--muted); animation:fadein .5s ease both; }
.av { display:inline-block; position:relative; line-height:0; cursor:pointer; outline:none; -webkit-tap-highlight-color:transparent; }
.av .hov { display:none; }
.av:hover .idle, .av:active .idle, .av:focus .idle { display:none; }
.av:hover .hov, .av:active .hov, .av:focus .hov { display:inline; }
.reveal .pop { animation:pop .8s cubic-bezier(.2,1.6,.4,1) .15s both; }
.reveal h2 { font-size:3rem; font-weight:900; letter-spacing:-.03em; margin:0; padding:0; animation:fadein .5s ease .6s both; }
.reveal .sub { display:inline-block; background:var(--accent); border:2px solid var(--ink); border-radius:99px; padding:2px 14px; font-weight:800; margin:6px 0 10px; animation:fadein .5s ease .75s both; }
.reveal p { margin:0 0 8px; animation:fadein .5s ease .9s both; }
.reveal ul { list-style:none; padding:0; margin:0; animation:fadein .5s ease 1.05s both; }
.reveal li { margin:4px 0; }
@keyframes pop { 0% { transform:scale(.2) rotate(-12deg); opacity:0; } 100% { transform:scale(1) rotate(0); opacity:1; } }
@keyframes fadein { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
@keyframes glow { 0%,100% { opacity:.55; transform:scale(.95); } 50% { opacity:1; transform:scale(1.05); } }
.tierbox { margin:.2rem 0 .7rem 0; max-width:520px; }
.tierbox .lab { display:flex; justify-content:space-between; font-size:.84rem; font-weight:700; margin-bottom:4px; }
.tierbox .bar { height:16px; background:#EFE8DA; border:2px solid var(--ink); border-radius:99px; overflow:hidden; }
.tierbox .bar div { height:100%; background:repeating-linear-gradient(45deg, var(--accent), var(--accent) 10px,
  color-mix(in srgb, var(--accent) 75%, #fff) 10px, color-mix(in srgb, var(--accent) 75%, #fff) 20px); border-right:2px solid var(--ink); }
.steps { display:flex; gap:6px; margin:.4rem 0 .2rem 0; }
.steps span { border:1.5px solid var(--ink); border-radius:99px; padding:0 10px; font-size:.76rem; background:#fff; color:var(--muted); }
.steps span.on { background:var(--accent); color:var(--ink); font-weight:800; }
.dex { display:grid; grid-template-columns:repeat(2, 1fr); gap:14px; }
.dex .line { background:var(--paper); border:2px solid var(--ink); border-radius:16px; padding:8px 6px; box-shadow:4px 4px 0 var(--ink); }
.dex .line h4 { margin:0 0 4px 8px; font-size:.95rem; }
.dex .imgs { display:grid; grid-template-columns:repeat(3, 1fr); text-align:center; font-size:.72rem; color:var(--muted); }
.dex .imgs b { display:block; font-size:.8rem; line-height:1.15; color:var(--ink); margin-top:2px; }
.lineup { display:grid; grid-template-columns:repeat(4, 1fr); gap:16px; margin:1rem 0 1.6rem 0; }
.lineup .one { text-align:center; background:var(--paper); border:2px solid var(--ink);
  border-radius:16px; padding:10px 6px 12px 6px; box-shadow:4px 4px 0 var(--ink); }
.lineup .one b { display:block; margin-top:2px; }
.lineup .one em { display:block; font-style:normal; font-size:.74rem; font-weight:700; }
.lineup .one span { font-size:.74rem; color:var(--muted); }
.speech { display:flex; gap:12px; align-items:center; margin:.2rem 0 1.1rem 0; }
.speech .say { background:var(--accent); border:2.5px solid var(--ink); border-radius:16px; padding:10px 16px;
  font-weight:700; box-shadow:4px 4px 0 var(--ink); }
[class*="st-key-card_"] { background:var(--paper); border:2.5px solid var(--ink); border-radius:18px;
  box-shadow:5px 5px 0 var(--ink); padding:14px 16px 10px 16px; margin-bottom:1.1rem; }
.thumb { aspect-ratio:460/215; background-size:cover; background-position:center; border-radius:12px;
  border:2px solid var(--ink); position:relative; }
.thumb.name { display:grid; place-items:center; padding:0 26px; text-align:center; }
.thumb.name span { font-size:1.35rem; font-weight:900; letter-spacing:-.02em; color:#2B2523; line-height:1.2; }
.rank { position:absolute; left:-10px; top:-10px; background:var(--accent); border:2px solid var(--ink);
  border-radius:50%; width:36px; height:36px; display:grid; place-items:center; font-weight:900; }
.gname { font-size:1.12rem; font-weight:800; margin:.6rem 0 .25rem 0; line-height:1.25; }
.chip { display:inline-block; border:1.5px solid var(--ink); border-radius:99px; padding:0 9px; font-size:.74rem;
  margin:0 4px 4px 0; background:#fff; }
.chip.hot { background:#FFE08A; font-weight:700; }
.stats { font-size:.84rem; color:var(--muted); margin:.1rem 0; }
.bubble { background:color-mix(in srgb, var(--accent) 22%, #fff); border:2px solid var(--ink); border-radius:14px;
  padding:9px 12px; margin:.55rem 0 .4rem 0; font-size:.93rem; font-weight:600; }
</style>
"""


# ------------------------------------------------------------------ setup
DEMO_DIR = config.ROOT / "artifacts_demo"      # output of extensions/demo_update.py (retrained on simulated recent data)


@st.cache_resource(show_spinner="Loading the recommender…")
def load_engine(kind: str = "base") -> Engine:
    return Engine(DEMO_DIR) if kind == "demo" else Engine()


def data_kind() -> str:
    """?data=demo switches to the extension-demo model (when it exists)."""
    return "demo" if st.query_params.get("data") == "demo" and (DEMO_DIR / "meta.json").exists() else "base"


def fetch_library(steam_input: str, key: str) -> list[dict]:
    """Fetch the Steam library. Deliberately not cached so the key never sits in a cache."""
    with st.spinner("Fetching your games from Steam…"):
        return get_owned_games(resolve_steamid(steam_input, key), key)


def server_api_key() -> str | None:
    """Optional operator key: Streamlit secrets, then the environment. Otherwise users paste their own key."""
    try:
        if "STEAM_API_KEY" in st.secrets:
            return st.secrets["STEAM_API_KEY"]
    except Exception:  # no secrets.toml at all
        pass
    return os.environ.get("STEAM_API_KEY")


HOUR_STEPS = {"a little (5 h)": 5, "a fair bit (30 h)": 30, "a lot (150 h)": 150, "way too much (600 h)": 600}
KIND_LABEL = {"custom": "✏️ Custom", "steam": "🎮 Steam"}


# ------------------------------------------------------------------ profiles (several per session)
def profiles() -> dict[str, dict]:
    """Profiles kept in the session. They vanish when the browser closes (nothing is stored on the server)."""
    st.session_state.setdefault("profiles", {})
    st.session_state.setdefault("next_pid", 1)
    return st.session_state.profiles


def add_profile(kind: str) -> None:
    store = profiles()
    n = sum(1 for x in store.values() if x["kind"] == kind) + 1
    pid = f"p{st.session_state.next_pid}"
    st.session_state.next_pid += 1
    store[pid] = {"kind": kind, "name": f"{'Custom' if kind == 'custom' else 'Steam'} {n}",
                  "picked": [], "hours": {}, "recent": {}, "library": [], "names": {},
                  "snapshot": None, "snap_names": {}}
    st.session_state.active = pid


def delete_profile(pid: str) -> None:
    store = profiles()
    store.pop(pid, None)
    st.session_state.pop(f"picked_{pid}", None)
    st.session_state.active = next(iter(store), None)


def custom_editor(engine: Engine, pid: str, prof: dict) -> list[dict]:
    """Custom profile: type in the games you played and for how long (no API needed)."""
    options = engine.profile_options()
    name_by_id = dict(zip(options.appid, options.name))
    picked_key = f"picked_{pid}"
    # Streamlit drops widget state while another profile is shown, so the picks live in the profile itself
    if picked_key not in st.session_state:
        st.session_state[picked_key] = list(prof["picked"])

    def load_example():
        label = st.session_state.get(f"example_{pid}")
        sample = next((x for x in engine.samples if x["label"] == label), None)
        if sample is None:
            return
        played = [g for g in sample["games"] if g["playtime_forever"] > 0]
        st.session_state[picked_key] = prof["picked"] = [g["appid"] for g in played]
        prof["hours"] = {g["appid"]: round(g["playtime_forever"] / 60, 1) for g in played}
        prof["recent"] = {g["appid"]: round(g["playtime_2weeks"] / 60, 1) for g in played}

    if engine.samples:
        st.selectbox("Fill with an example profile", [x["label"] for x in engine.samples], index=None,
                     key=f"example_{pid}", on_change=load_example, placeholder="Made-up example gamers, one per character")
    name_by_id.update({a: engine.name_of(a) or f"App {a}" for a in st.session_state[picked_key] if a not in name_by_id})
    picked = st.multiselect("Games you have played", list(name_by_id), key=picked_key,
                            format_func=lambda a: name_by_id.get(a, str(a)), placeholder="Search by game title")
    prof["picked"] = list(picked)
    if not picked:
        return []
    table = pd.DataFrame({
        "appid": picked,
        "Game": [name_by_id.get(a, str(a)) for a in picked],
        "Hours played": [float(prof["hours"].get(a, 30.0)) for a in picked],
        "Last 2 weeks (h)": [float(prof["recent"].get(a, 0.0)) for a in picked],
    })
    edited = st.data_editor(
        table, hide_index=True, width="stretch", height=min(38 * (len(table) + 1) + 4, 320),
        disabled=["Game"], column_order=["Game", "Hours played", "Last 2 weeks (h)"],
        column_config={
            "Game": st.column_config.TextColumn(width=170),
            "Hours played": st.column_config.NumberColumn("Total h", min_value=0, max_value=20000, step=1, format="%.1f", width=70),
            "Last 2 weeks (h)": st.column_config.NumberColumn("Last 2 wks", min_value=0, max_value=336, step=1, format="%.1f", width=70),
        }, key=f"hours_{pid}_{hash(tuple(picked)) % 10**6}")
    prof["hours"].update(dict(zip(edited.appid, edited["Hours played"])))
    prof["recent"].update(dict(zip(edited.appid, edited["Last 2 weeks (h)"])))
    st.caption("Rough numbers are fine: " + " · ".join(HOUR_STEPS))
    return [{"appid": int(a), "playtime_forever": int(h * 60), "playtime_2weeks": int(r * 60)}
            for a, h, r in zip(edited.appid, edited["Hours played"], edited["Last 2 weeks (h)"])]


def steam_editor(pid: str, prof: dict) -> tuple[list[dict], dict[int, str]]:
    """Steam profile: paste your own API key and load your games and playtime by Steam ID."""
    server_key = server_api_key()
    if server_key:
        key = server_key
        st.caption("Using the API key configured for this app.")
    else:
        key = st.text_input(
            "Steam Web API key", type="password", key="user_api_key",
            placeholder="Key copied from steamcommunity.com/dev/apikey",
            help="The key lives in memory for this browser session only. It is never saved or logged. Keep it to yourself.")
        st.markdown("[🔑 Get a key](https://steamcommunity.com/dev/apikey) · sign in, enter `localhost` as the domain, register, then copy the key")
    with st.expander("Checklist before loading", expanded=not prof["library"]):
        st.markdown(
            "1. **API key** — Steam only issues keys to accounts with the "
            "[Steam Guard Mobile Authenticator](https://help.steampowered.com/en/faqs/view/6891-E071-C9D9-0134) "
            "(Steam mobile app → Steam Guard → Add authenticator).\n"
            "2. **Steam ID** — paste your profile URL or 17-digit ID. Login names and display names don't work. "
            "(Steam → your profile → right-click → *Copy Page URL*)\n"
            "3. **Privacy** — Steam → Edit Profile → Privacy Settings: set **My profile** and **Game details** to *Public*, "
            "and untick *Always keep my total playtime private*. Changes can take a few minutes to apply.\n"
            "4. **Games** — the account needs games it has played; free games count once played.")
    steam_input = st.text_input("Steam ID or profile URL", key=f"steamid_{pid}",
                                placeholder="7656119… or steamcommunity.com/id/…")
    if st.button("Load my games", key=f"fetch_{pid}", type="primary", disabled=not (key and steam_input), width="stretch"):
        try:
            games = fetch_library(steam_input, key)
            prof["library"] = games
            prof["names"] = {g["appid"]: g["name"] for g in games if g.get("name")}
            if games and not any(g["playtime_forever"] > 0 for g in games):
                st.warning(f"Loaded {len(games):,} games, but every playtime is 0. In Steam's Privacy Settings, untick "
                           "'Always keep my total playtime private', or add hours in a custom profile.")
            elif games:
                st.success(f"Loaded {len(games):,} games.")
            else:
                st.warning("Steam returned an empty library for this account. Check that it owns games, or use a custom profile.")
        except PrivateProfile:
            st.error("Steam says this profile's 'Game details' are private. Set both 'My profile' and 'Game details' "
                     "to Public in Steam's Privacy Settings. Changes can take a few minutes to reach the API — try again shortly, "
                     "or use a custom profile.")
        except SteamAPIError as e:
            st.error(f"Couldn't load from Steam: {e}")
    if prof["library"]:
        played = sum(1 for g in prof["library"] if g["playtime_forever"] > 0)
        st.caption(f"{len(prof['library']):,} games loaded ({played} played) · press again to refresh.")
    else:
        st.caption("Nothing loaded yet — see the checklist above if Steam refuses.")
    return prof["library"], prof["names"]


def create_character(pid: str, library: list[dict], names: dict) -> None:
    """'Create my character': freeze the current input as the profile's snapshot and queue the reveal."""
    prof = profiles()[pid]
    prof["snapshot"] = [dict(g) for g in library]
    prof["snap_names"] = dict(names)
    st.session_state.just_created = pid


def loading_animation(persona: Persona | None) -> None:
    """Creation sequence: black silhouette + analysis steps, then the reveal."""
    import time

    box = st.empty()
    silhouette = avatar_data_uri(persona.key, persona.tier, 220) if persona else ""
    steps = ["Reading your play history…", "Adding up hours per genre…", "Comparing you with the average player…",
             "Checking your class…", "Finding games that suit you…"]
    for i, text in enumerate(steps):
        pct = (i + 1) / len(steps) * 100
        img = (f'<img class="shadow" src="{silhouette}" width="220" height="275" alt="">' if silhouette else
               '<div style="font-size:96px">❔</div>')
        box.markdown(
            f'<div class="loading">{img}<div class="q">Your character is…?</div>'
            f'<div class="lbar"><div style="width:{pct:.0f}%"></div></div><div class="lstep">{text}</div></div>',
            unsafe_allow_html=True)
        time.sleep(0.55)
    box.empty()


def reveal_html(persona: Persona, tier_hours: list[float]) -> str:
    """Reveal screen: 'Your character is …!'"""
    p = P[persona.key]
    genre = "·".join(p["genres"])
    lines = [f"You play {genre} games <b>{persona.lifts[persona.key]:.1f}×</b> more than the average player",
             f"<b>{persona.tier_hours:,.0f} hours</b> of {genre} → {persona.tier_label}"]
    if persona.secondary:
        s2 = P[persona.secondary]
        lines.append(f"<b>Hybrid</b> with a strong {s2['emoji']} {s2['name']} streak")
    if persona.recent:
        r = P[persona.recent]
        lines.append(f"Lately in {r['emoji']} <b>{r['name']} mode</b>")
    if persona.next_hours is not None:
        lines.append(f"{persona.next_hours - persona.tier_hours:,.0f} more hours to {config.TIER_NAMES[persona.key][persona.tier + 1]}")
    items = "".join(f"<li>{x}</li>" for x in lines)
    return (f'<div class="reveal" style="--accent:{p["color"]}">'
            f'<div class="kick">Your character is</div>'
            f'{avatar_html(persona.key, persona.tier, 288, "pop")}'
            f'<h2>{p["emoji"]} {persona.tier_name}</h2>'
            f'<div class="sub">{p["name"]} line · {persona.tier_label}</div>'
            f'<p>{p["desc"]}</p><ul>{items}</ul></div>')


def played_phrase(minutes: float, manual: bool) -> str:
    if manual:
        return "loved"
    if minutes >= 60:
        return f"put {minutes / 60:,.0f} hours into"
    return f"tried {max(minutes, 1):.0f} minutes of"


def price_text(price: float, currency: str) -> str:
    if price is None or math.isnan(price):
        return ""
    if price == 0:
        return "Free"
    symbol = CURRENCY.get(currency, "")
    return f"{symbol}{price:,.0f}" if currency == "KRW" else f"{symbol}{price:,.2f}"


# ------------------------------------------------------------------ page pieces
def lineup_html() -> str:
    cards = "".join(
        f'<div class="one">{avatar_html(k, 1, 106, alt=p["name"])}'
        f'<b>{p["emoji"]} {p["name"]}</b><span>{" · ".join(p["genres"])}</span></div>'
        for k, p in P.items())
    return f'<div class="lineup">{cards}</div>'


def dex_html() -> str:
    """Class chart: 8 lines × 3 tiers."""
    lines = ""
    for k, p in P.items():
        imgs = "".join(
            f'<div>{avatar_html(k, t, 96, lazy=True)}<b>{config.TIER_NAMES[k][t]}</b>'
            f'{config.TIER_LABELS[t]}</div>' for t in range(3))
        lines += f'<div class="line"><h4>{p["emoji"]} {p["name"]} line</h4><div class="imgs">{imgs}</div></div>'
    return f'<div class="dex">{lines}</div>'


def tier_html(persona: Persona, thresholds: list[float]) -> str:
    """Current class + progress bar to the next one."""
    names = config.TIER_NAMES[persona.key]
    steps = "".join(f'<span class="{"on" if t == persona.tier else ""}">{config.TIER_LABELS[t]} · {names[t]}</span>'
                    for t in range(3))
    genre = "·".join(P[persona.key]["genres"])
    if persona.next_hours is None:
        lab = f"<span>{genre} {persona.tier_hours:,.0f} h</span><span>Final class reached 🎉</span>"
        width = 100
    else:
        start = 0.0 if persona.tier == 0 else thresholds[0]
        width = (persona.tier_hours - start) / max(persona.next_hours - start, 1e-6) * 100
        lab = (f"<span>{genre} {persona.tier_hours:,.0f} h</span>"
               f"<span>{persona.next_hours - persona.tier_hours:,.0f} h to {names[persona.tier + 1]}</span>")
    return (f'<div class="steps">{steps}</div><div class="tierbox"><div class="lab">{lab}</div>'
            f'<div class="bar"><div style="width:{max(3, min(100, width)):.0f}%"></div></div></div>')


def persona_html(persona: Persona, top_games: list[tuple[str, float]], manual: bool, thresholds: list[float]) -> str:
    p = P[persona.key]
    tier = 1 if manual else persona.tier  # picking games without hours gives no playtime, so no tier
    badges = f'<span class="badge plain">{p["name"]} line</span>'
    if persona.secondary:
        s2 = P[persona.secondary]
        badges += f'<span class="badge">Hybrid · {s2["emoji"]} {s2["name"]} streak</span>'
    if persona.recent:
        r = P[persona.recent]
        badges += f'<span class="badge plain">Lately in {r["emoji"]} {r["name"]} mode</span>'
    title = p["name"] if manual else persona.tier_name
    growth = ('<div class="small" style="margin:.3rem 0 .6rem">Without playtime we can\'t tell your class yet. '
              'Add hours or load your Steam profile to see it.</div>') if manual else tier_html(persona, thresholds)
    # bar length = how many times more than the average user (the deciding rule). Dashed line = average (1×).
    rows = ""
    scale = max(max(persona.lifts.values()), 1.0) * 1.05
    for k in KEYS:
        share, lift = persona.shares[k], persona.lifts[k]
        cls = "row top" if k in (persona.key, persona.secondary) else ("row out" if share < MIN_SHARE else "row")
        rows += (f'<div class="{cls}"><div>{P[k]["emoji"]} {P[k]["name"]}</div>'
                 f'<div class="track"><div class="fill" style="width:{lift / scale * 100:.0f}%;background:{P[k]["color"]}"></div>'
                 f'<div class="avg" style="left:{1 / scale * 100:.0f}%"></div></div>'
                 f'<div class="num">{lift:.1f}× average · {share:.0%} of play</div></div>')
    rows += (f'<div class="small">Bars show how many times more you play a genre than the average player (dashed line = average). '
             f'Faded rows are under {MIN_SHARE:.0%} of your playtime, so they can\'t be your character.</div>')
    if manual:
        basis = f"Based on {persona.n_games} games you picked"
    else:
        games = ", ".join(f"{html.escape(n)} {m / 60:,.0f} h" for n, m in top_games)
        basis = f"Based on {persona.n_games} played games · most played: {games}"
    return (f'<div class="persona" style="--accent:{p["color"]}"><div class="who">{avatar_html(persona.key, tier, 184, alt=title)}</div>'
            f'<div style="flex:1"><div class="kicker">YOUR PLAY STYLE</div><h2>{p["emoji"]} {title}</h2>'
            f'<div>{badges}</div><p>{p["desc"]}</p>{growth}<div class="bars">{rows}</div>'
            f'<div class="small" style="margin-top:.6rem">{basis}</div></div></div>')


def card_html(rank: int, rec: Recommendation, voice: str | None, manual: bool) -> str:
    chips = "".join(f'<span class="chip">{html.escape(g)}</span>' for g in rec.genres[:4])
    price = price_text(rec.price, rec.currency)
    if price:
        chips += f'<span class="chip">{price}</span>'
    if rec.appid in st.session_state.get("new_ids", ()):
        chips += '<span class="chip new">🆕 Added with new data</span>'
    if rec.recent_good:
        chips += f'<span class="chip hot">Last {config.RECENT_DAYS} days: {rec.recent_ratio:.0%} positive ({rec.recent_n})</span>'
    if rec.reason_name and voice:
        reason = P[voice]["reason"].format(game=html.escape(rec.reason_name),
                                           played=played_phrase(rec.reason_minutes, manual))
    elif rec.reason_name:
        reason = f"You {played_phrase(rec.reason_minutes, manual)} “{html.escape(rec.reason_name)}”? This one should suit you too."
    else:
        reason = "One of the games reviewers recommend most."
    who = P[voice]["emoji"] + " " if voice else ""
    summary = f'<div class="stats">{html.escape(rec.summary)}</div>' if rec.summary else ""
    if config.SHOW_STORE_IMAGES:
        thumb = (f'<div class="thumb" style="background-image:url(\'{rec.header_image}\'), '
                 f'linear-gradient(135deg, var(--accent), #fff)"><div class="rank">{rank}</div></div>')
    else:  # no publisher artwork; a card made from the title instead
        hue = rec.appid * 47 % 360
        thumb = (f'<div class="thumb name" style="background:linear-gradient(135deg, hsl({hue} 70% 78%), hsl({(hue + 40) % 360} 75% 90%))">'
                 f'<div class="rank">{rank}</div><span>{html.escape(rec.name)}</span></div>')
    return (thumb
            + f'<div class="gname">{html.escape(rec.name)}</div><div>{chips}</div>'
            f'<div class="stats">{rec.pos_ratio:.0%} positive · {rec.n_reviews:,} reviews</div>{summary}'
            f'<div class="bubble">{who}{reason}</div>')


def on_vote(widget_key: str, **fields) -> None:
    vote = st.session_state.get(widget_key)
    if vote is not None:
        log_event("vote", vote=int(vote), **fields)
        name = fields.get("name", "this game")
        if vote == 1:
            st.toast(f"👍 Glad you like “{name}”! Feedback saved.")
        else:
            st.toast(f"👎 Not for you — noted for next time.")


# ------------------------------------------------------------------ app
def main() -> None:
    kind = data_kind()
    engine = load_engine(kind)
    meta = engine.meta
    demo = meta.get("demo_synthetic")
    new_ids = {int(a) for a in demo["new_games"]} if demo else set()
    st.session_state["new_ids"] = new_ids
    st.session_state.setdefault("sid", uuid.uuid4().hex[:10])
    st.markdown(CSS, unsafe_allow_html=True)

    # ---------- sidebar: input
    with st.sidebar:
        st.markdown("### ① Profile")
        store = profiles()
        if not store:
            add_profile("custom")
        a, b = st.columns(2)
        a.button("＋ Custom", on_click=add_profile, args=("custom",), width="stretch",
                 help="Type in your games and hours")
        b.button("＋ Steam", on_click=add_profile, args=("steam",), width="stretch",
                 help="Load your games and hours with your own Steam API key")
        ids = list(store)
        if st.session_state.get("active") not in store:
            st.session_state.active = ids[0]
        pid = st.selectbox("Choose profile", ids, key="active",
                           format_func=lambda i: f"{KIND_LABEL[store[i]['kind']]} · {store[i]['name']}")
        prof = store[pid]
        c, d = st.columns([3, 1], vertical_alignment="bottom")
        prof["name"] = c.text_input("Name", value=prof["name"], key=f"name_{pid}", max_chars=20)
        d.button("Delete", key=f"del_{pid}", on_click=delete_profile, args=(pid,), disabled=len(store) == 1, width="stretch")

        names: dict[int, str] = {}
        manual = False  # both kinds carry playtime, so classes are assigned
        mode = prof["kind"]
        if mode == "custom":
            library = custom_editor(engine, pid, prof)
        else:
            library, names = steam_editor(pid, prof)
        created = prof["snapshot"] is not None
        st.button("✨ Create my character" if not created else "🔄 Re-create with these games", key=f"create_{pid}",
                  type="primary", width="stretch", disabled=not library,
                  on_click=create_character, args=(pid, library, names))
        if not library:
            st.caption("Add a game to enable the button.")
        elif created and library != prof["snapshot"]:
            st.caption("✏️ Press 'Re-create' to apply your changes.")
        st.caption("Profiles live in this browser session only and are never stored on the server.")

        st.markdown("### ② Recommendation settings")
        model_keys = list(engine.models)
        rec_model = st.radio(
            "Recommend by", model_keys, horizontal=True,
            index=model_keys.index(engine.default_model),
            format_func=lambda k: config.RECOMMENDERS[k]["label"],
            help="\n\n".join(f"**{config.RECOMMENDERS[k]['label']}**: {config.RECOMMENDERS[k]['desc']}" for k in model_keys))
        st.caption(config.RECOMMENDERS[rec_model]["desc"])
        exclude_owned = st.toggle("Hide games I own", value=True,
                                  help="Turn off to include games you own but never played. Games you have played are always hidden.")
        genres = st.multiselect("Genres", engine.all_genres, placeholder="All")
        recent_only = st.toggle(
            f"Only games rated well in the last {config.RECENT_DAYS} days", value=False,
            help=f"Games with at least {config.RECENT_MIN_REVIEWS} reviews and {config.RECENT_MIN_RATIO:.0%}+ positive "
                 f"in the {config.RECENT_DAYS} days before the data date ({meta['snapshot_date']})")
        top_n = st.slider("How many", 4, 20, 8, step=2)
        st.caption(f"Data as of {meta['snapshot_date']} · {meta['n_reviews']:,} reviews · "
                   f"{engine.n_recommendable:,} games to recommend")
        if (DEMO_DIR / "meta.json").exists():
            def switch_data():
                if st.session_state.demo_toggle:
                    st.query_params["data"] = "demo"
                else:
                    st.query_params.pop("data", None)
            st.toggle("🧪 Extension demo: model retrained on new data", value=kind == "demo", key="demo_toggle",
                      on_change=switch_data,
                      help="Shows what changes when the model is retrained on fresh reviews and playtime from Steam. "
                           "The records for the newer games are simulated (extensions/demo_update.py).")

    # ---------- main area
    st.markdown('<h1 class="hero">🧭 GPS: <span style=\"font-weight:600;opacity:.7\">Game Pick Scout</span></h1>'
                '<p class="lede">Turn your play history into a character — then let it pick your next game.</p>',
                unsafe_allow_html=True)
    if demo:
        st.markdown(
            f'<div class="demo-banner"><b>🧪 Extension demo</b> — data as of {meta["snapshot_date"]}<br>'
            f'The 2016 data plus reviews and playtime for <b>{len(new_ids)} games released later</b>, retrained with the same code. '
            f'Games tagged <b>🆕 Added with new data</b> are the newcomers.<br>'
            f'<span style="font-size:.85rem">⚠️ The {demo["n_synthetic_reviews"]:,} reviews and '
            f'{demo["n_synthetic_library_rows"]:,} playtime records for the new games are <b>simulated</b>, not real users. '
            f'In production the same pipeline runs on data collected through the Steam API.</span></div>',
            unsafe_allow_html=True)
    # results use the snapshot taken when 'Create' was pressed, not the live input
    library, names = prof["snapshot"] or [], prof["snap_names"]
    if not library:
        st.markdown(lineup_html(), unsafe_allow_html=True)
        st.info("Add your games on the left and press **✨ Create my character** to meet yours. "
                "New here? Try **Fill with an example profile**. You can keep several profiles (＋ Custom / ＋ Steam).")
        with st.expander("Class chart — play a genre longer to reach your 1st and 2nd class"):
            st.markdown(dex_html(), unsafe_allow_html=True)
        return

    # ---------- character
    persona = engine.persona(library)
    tier_hours = meta.get("tier_hours", config.DEFAULT_TIER_HOURS)
    just_created = st.session_state.get("just_created") == pid
    if just_created:  # right after creation only: loading sequence, then the reveal
        st.session_state.just_created = None
        loading_animation(persona)
    accent = P[persona.key]["color"] if persona else "#FFE08A"
    if persona and just_created:
        st.markdown(f"<style>:root{{--accent:{accent}}}</style>" + reveal_html(persona, tier_hours[persona.key]),
                    unsafe_allow_html=True)
    elif persona:
        played = sorted((g for g in library if g["playtime_forever"] > 0), key=lambda g: -g["playtime_forever"])
        top_games = [(names.get(g["appid"]) or engine.name_of(g["appid"]), g["playtime_forever"]) for g in played]
        top_games = [(n, m) for n, m in top_games if n][:3]
        st.markdown(f"<style>:root{{--accent:{accent}}}</style>" + persona_html(persona, top_games, manual, tier_hours[persona.key]),
                    unsafe_allow_html=True)
    else:
        st.markdown(f"<style>:root{{--accent:{accent}}}</style>", unsafe_allow_html=True)
        st.info("None of these games have genre info, so no character this time. Recommendations still work.")

    # ---------- lens (see through another character's eyes)
    lens_options = ["mine", *KEYS]
    choice = st.pills("Whose eyes should pick?", lens_options, default="mine",
                      format_func=lambda k: "My own style" if k == "mine" else f"{P[k]['emoji']} {P[k]['name']}")
    lens = None if choice in (None, "mine") else choice
    voice = lens or (persona.key if persona else None)
    if lens:
        st.markdown(f"<style>:root{{--accent:{P[lens]['color']}}}</style>"
                    f'<div class="speech">{avatar_html(lens, 1, 70)}'
                    f'<div class="say">{P[lens]["lens"]}</div></div>', unsafe_allow_html=True)

    result = engine.recommend(library, top_n=top_n, lens=lens, genres=genres,
                              exclude_owned=exclude_owned, recent_good_only=recent_only, model=rec_model)
    if result.cold:
        st.info("The recommender doesn't know any of these games yet, so here are the games reviewers recommend most.")
    if not result.items:
        st.warning("Nothing matches. Try loosening the genre or 'rated well recently' filters.")
        return

    # ---------- recommendation cards
    context = {"sid": st.session_state.sid, "mode": mode, "model": rec_model,
               "persona": persona.key if persona else None, "lens": lens}
    columns = st.columns(2, gap="medium")
    for i, rec in enumerate(result.items):
        with columns[i % 2]:
            with st.container(key=f"card_{rec.appid}"):
                st.markdown(card_html(i + 1, rec, voice, manual), unsafe_allow_html=True)
                left, right = st.columns([1, 1], vertical_alignment="center")
                widget_key = f"vote_{rec.appid}"
                with left:
                    st.feedback("thumbs", key=widget_key, on_change=on_vote, args=(widget_key,),
                                kwargs={**context, "appid": rec.appid, "name": rec.name, "rank": i + 1})
                with right:
                    st.link_button("View in store", rec.store_url, width="stretch")

    # ---------- overall feedback
    st.divider()
    st.markdown("#### How were these picks?")
    with st.form("overall", border=False):
        a, b = st.columns(2)
        with a:
            st.caption("Overall satisfaction")
            stars = st.feedback("stars", key="overall_stars")
        with b:
            st.caption("Does the character fit you?")
            fits = st.feedback("thumbs", key="overall_fits")
        comment = st.text_area("Anything else?", placeholder="What you liked, odd picks, features you'd want", height=80)
        if st.form_submit_button("Send feedback"):
            log_event("overall", **context, stars=None if stars is None else stars + 1,
                      persona_fits=None if fits is None else int(fits), comment=comment.strip(),
                      shown=[r.appid for r in result.items])
            st.success("Thank you! Your feedback was saved.")

    data_line = (f"- **Data** Extension-demo model (as of {meta['snapshot_date']}; records for the newer games are simulated).\n" if demo else
                 f"- **Data** Public dataset (UCSD) up to September 2016 (as of {meta['snapshot_date']}).\n")
    with st.expander("How does it work?"):
        st.markdown(
            "- **Two ways to recommend** (pick in ② on the left)\n"
            "  - **Play-based**: learns from what 67,000 other players played for an hour or more — "
            "'people who played this also played that'. Most accurate in our tests.\n"
            f"  - **Review-based**: learns only from the 'Recommended' votes among {meta['n_reviews']:,} reviews. "
            "Longer playtime before recommending counts as a stronger signal.\n"
            + data_line +
            "- **Instant** Neither model is retrained for you; your profile is scored on the spot.\n"
            "- **Reasons** Each score is split by how much each of your games contributed; the biggest one is shown.\n"
            "- **Character** Hours per genre (log-scaled) compared with the average player; the genre you play unusually often wins.\n"
            "- **Classes** Top 50% of playtime among players with the same character = 1st class, top 15% = 2nd class.\n"
            "- **Review highlights** Review text is never stored; we only count which aspects (story, co-op, …) positive reviews mention.\n"
            "- **Privacy** Your Steam ID and library are never stored. Only 👍/👎 and the feedback you send are saved.")

    st.caption(
        "An unofficial student project, not affiliated with Valve Corporation. Valve, Steam and their logos are trademarks of Valve Corporation. "
        "Game info and review/playtime statistics come from a public research dataset released by UC San Diego (originally collected from Steam); "
        "Steam profiles are loaded through the Steam Web API. Review text is never stored or shown — only the share of reviews praising each aspect. "
        "Characters are original images generated with ChatGPT (OpenAI). "
        "Data: Steam Video Game and Bundle Data (McAuley Lab, UCSD) · Steam Store Games (Nik Davis, CC BY 4.0). "
        "Privacy: your API key, Steam ID, library and profiles are used only to compute recommendations and are never stored. Only 👍/👎 and feedback text are saved.")

    if st.query_params.get("admin") == "1":
        with st.expander("Admin: feedback log"):
            rows = read_log()
            st.write(f"{len(rows):,} records")
            if rows:
                st.dataframe(rows[-200:], width="stretch")
                st.download_button("Download feedback.jsonl", LOG_PATH.read_bytes(), "feedback.jsonl")


main()
