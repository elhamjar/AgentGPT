"""Streamlit dashboard: plan, episodes & captions, votes, analytics. Start: python -m studio dashboard"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit runs this file as a script

import streamlit as st  # noqa: E402

from studio import ROOT, analytics, captions, db, scheduler  # noqa: E402
from studio import story as story_mod  # noqa: E402
from studio.publish import PLATFORMS, dry_run  # noqa: E402
from studio.render import render_episode  # noqa: E402

FMT = scheduler.FMT
st.set_page_config(page_title="Shorts Studio", page_icon="🎬", layout="wide")


@st.cache_resource
def connection():
    return db.connect()


con = connection()
st.title("🎬 Shorts Studio")
if dry_run():
    st.info("Testmodus: PUBLISH_DRY_RUN=1 – es wird nichts wirklich gepostet (Log: output/dryrun.jsonl).")

# --- sidebar: choose or create a series ---------------------------------------------
series_rows = con.execute("SELECT * FROM series ORDER BY id DESC").fetchall()
with st.sidebar:
    st.header("Serie")
    labels = {f"#{r['id']} – {Path(r['story_path']).stem}": r for r in series_rows}
    choice = st.selectbox("Serie wählen", list(labels) or ["(noch keine)"])
    with st.expander("➕ Neue Serie", expanded=not series_rows):
        stories = sorted((ROOT / "stories").glob("*.json"))
        story_file = st.selectbox("Geschichte", stories, format_func=lambda p: p.name)
        day = st.date_input("Erste Folge am", datetime.now().date() + timedelta(days=1))
        clock = st.time_input("um", datetime.strptime("18:00", "%H:%M").time())
        every = st.number_input("Abstand zwischen Folgen (Stunden)", 1.0, 168.0, 24.0)
        plats = st.multiselect("Plattformen", PLATFORMS, default=list(PLATFORMS))
        if st.button("Serie anlegen") and story_file:
            try:
                sid = scheduler.create_series(con, story_file, datetime.combine(day, clock), every, plats)
                st.success(f"Serie {sid} angelegt.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

if not series_rows:
    st.write("Lege links eine Serie an.")
    st.stop()

series = labels[choice]
sid = series["id"]
story = scheduler.load_story(series)
levels = story_mod.levels(story)
releases = {r["level"]: r["release_at"] for r in con.execute("SELECT * FROM releases WHERE series_id=?", (sid,))}
decisions = {r["level"]: r for r in con.execute("SELECT * FROM decisions WHERE series_id=?", (sid,))}
posts = con.execute("SELECT * FROM posts WHERE series_id=? ORDER BY id", (sid,)).fetchall()
st.subheader(story["title"])

tab_plan, tab_eps, tab_votes, tab_stats = st.tabs(["📅 Plan", "🎞️ Episoden & Captions", "🗳️ Abstimmung", "📈 Analyse"])

with tab_plan:
    st.caption("Pro Ebene der Geschichte ein Termin. Der Scheduler (`python -m studio run`) postet zur eingestellten Zeit.")
    new_times = {}
    for level in sorted(releases):
        when = datetime.strptime(releases[level], FMT)
        c1, c2, c3 = st.columns([1, 1, 3])
        d = c1.date_input(f"Teil {level + 1}", when.date(), key=f"d{level}")
        t = c2.time_input("Uhrzeit", when.time(), key=f"t{level}")
        new_times[level] = datetime.combine(d, t).strftime(FMT)
        dec = decisions.get(level)
        c3.write(f"**{dec['episode_id']}** – {dec['how']}" if dec else "noch offen")
    plats = st.multiselect("Plattformen dieser Serie", PLATFORMS, default=[p for p in series["platforms"].split(",") if p])
    if st.button("💾 Zeiten & Plattformen speichern"):
        with con:
            for level, when in new_times.items():
                con.execute("UPDATE releases SET release_at=? WHERE series_id=? AND level=?", (when, sid, level))
            con.execute("UPDATE series SET platforms=? WHERE id=?", (",".join(plats), sid))
        st.rerun()
    open_levels = [lv for lv in sorted(releases) if lv not in decisions]
    if open_levels and st.button(f"🚀 Jetzt posten (Teil {open_levels[0] + 1})"):
        with con:
            con.execute("UPDATE releases SET release_at=? WHERE series_id=? AND level=?", (scheduler.now_str(), sid, open_levels[0]))
        with st.spinner("Rendern und Hochladen ..."):
            st.code("\n".join(scheduler.run_once(con)) or "Nichts zu tun.")
    st.markdown("**Posts**")
    for p in posts:
        c1, c2 = st.columns([4, 1])
        c1.write(f"{p['episode_id']} · {p['platform']} · **{p['status']}** · {p['remote_id'] or ''} {p['error'] or ''}")
        if p["status"] in ("failed", "uploading") and c2.button("Erneut versuchen", key=f"retry{p['id']}",
                                                               help="Nur klicken, wenn das Video auf der Plattform NICHT online ist."):
            with con:
                con.execute("DELETE FROM posts WHERE id=?", (p["id"],))
            st.rerun()

with tab_eps:
    for eid in sorted(story["episodes"], key=lambda e: (levels[e], e)):
        ep = story["episodes"][eid]
        with st.expander(f"Teil {levels[eid] + 1} · {eid} · {ep['title']}"):
            video = scheduler.video_path(story, eid)
            c1, c2 = st.columns([1, 2])
            if video.exists():
                c1.video(str(video))
            if c1.button("🎬 Rendern" if not video.exists() else "🎬 Neu rendern", key=f"r{eid}"):
                with st.spinner("Rendere (ca. 30–60 s) ..."):
                    render_episode(story, eid, video)
                st.rerun()
            c2.write(f"**Hook:** {ep['hook']}")
            for platform in PLATFORMS:
                cap = scheduler.caption_for(con, sid, story, eid, platform, None)
                title = c2.text_input(f"{platform} Titel", cap["title"], key=f"ti{eid}{platform}")
                text = c2.text_area(f"{platform} Caption", cap["text"], height=180, key=f"tx{eid}{platform}")
                if c2.button(f"Caption {platform} speichern", key=f"s{eid}{platform}"):
                    with con:
                        con.execute("INSERT OR REPLACE INTO captions VALUES (?,?,?,?,?)", (sid, eid, platform, title, text))
                    st.success("Gespeichert – wird beim Posten verwendet.")

with tab_votes:
    st.caption(f"Kommentare mit A/B werden gezählt (YouTube + Instagram; TikTok bietet kein Kommentar-API). "
               f"Gleichstand → Option {story.get('default_option', 'A')}. {captions.CTA}")
    for level in sorted(decisions):
        eid = decisions[level]["episode_id"]
        ep = story["episodes"][eid]
        if ep.get("ending"):
            continue
        st.markdown(f"**Teil {level + 1}: {ep['title']}** – {ep['question']}")
        rows = con.execute("SELECT * FROM votes WHERE series_id=? AND episode_id=?", (sid, eid)).fetchall()
        st.table([{"Plattform": r["platform"], f"A: {ep['options']['A']['label']}": r["a"],
                   f"B: {ep['options']['B']['label']}": r["b"], "Stand": r["fetched_at"]} for r in rows] or [{"Info": "noch keine Daten"}])
        if st.button("Stimmen jetzt abrufen", key=f"v{eid}"):
            log = []
            st.write(scheduler.tally(con, sid, eid, story, log), log)
        if level + 1 in releases and level + 1 not in decisions:
            pick = st.radio("Entscheidung für den nächsten Teil", ["Automatisch (Kommentare)", "A", "B"], key=f"o{eid}", horizontal=True)
            if pick != "Automatisch (Kommentare)" and st.button("Manuell festlegen", key=f"m{eid}"):
                with con:
                    con.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (sid, level + 1, ep["options"][pick]["next"],
                                                                              f"manuell -> {pick}", scheduler.now_str()))
                st.rerun()
        elif level + 1 in decisions:
            st.write(f"Entschieden: **{decisions[level + 1]['episode_id']}** ({decisions[level + 1]['how']})")

with tab_stats:
    st.caption(analytics.__doc__)
    if st.button("Statistiken jetzt abrufen"):
        log = []
        scheduler.poll_stats(con, datetime.now(), log, max_age_min=0)
        if log:
            st.warning("\n".join(log))
    rows = [r for r in analytics.table(con) if r["series_id"] == sid]
    if rows:
        st.dataframe([{k: r[k] for k in ("episode_id", "platform", "views", "likes", "comments", "shares",
                                          "vph", "engagement", "score", "label")} for r in rows])
        st.bar_chart({"Views": {f"{r['episode_id']} {r['platform']}": r["views"] for r in rows}})
    else:
        st.write("Noch keine Statistiken – sie werden alle 30 Minuten vom Scheduler geholt.")
