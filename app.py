import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import streamlit as st
from datetime import date, datetime
import importlib.util

def _load_mod(name, fname):
    spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(os.path.abspath(__file__)), fname))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_mo = _load_mod("local_odds_sync", "odds_sync.py")
load_day_cache, sync_day_cache = _mo.load_day_cache, _mo.sync_day_cache
from pro_features import render_ticket_pdf

_m = _load_mod("local_courses_api", "courses_api.py")
get_pmu_races, get_race_participants, get_default_race_index, enrich_with_turfbzh, PMUApiError = (
    _m.get_pmu_races, _m.get_race_participants, _m.get_default_race_index, _m.enrich_with_turfbzh, _m.PMUApiError
)
from pmu_engine import rank_pmu_horses, generate_pmu_tickets
from ads_config import TOP_BANNER, TICKET_RESULT_BANNER

st.set_page_config(page_title="CoteSport & PMU Pro", page_icon="🏆", layout="centered", initial_sidebar_state="collapsed")
if os.path.exists("style.css"):
    st.markdown(f"<style>{open('style.css', encoding='utf-8').read()}</style>", unsafe_allow_html=True)

HIST_FILE = "tickets_history.json"
def load_j(p, d):
    if os.path.exists(p):
        try: return json.load(open(p, encoding="utf-8"))
        except Exception: return d
    return d

def save_j(p, d):
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

st.session_state.setdefault("tickets", load_j(HIST_FILE, []))
st.session_state.setdefault("page", "🏠 Accueil")

st.markdown("<h2 style='text-align:center;margin-bottom:4px;'>🏆 CoteSport & PMU Pro</h2>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center;color:#64748b;font-size:14px;margin-top:0;'>Générateur IA 100 % Gratuit • Sans inscription</p>", unsafe_allow_html=True)

pages = ["🏠 Accueil", "🐎 Quinté+ PMU", "⚽ Foot CoteSport", "🏆 Gains & Historique"]
nav = st.radio("Navigation", pages, index=pages.index(st.session_state["page"]), horizontal=True, label_visibility="collapsed")
if nav != st.session_state["page"]:
    st.session_state["page"] = nav
    st.rerun()

st.divider()
st.components.v1.html(TOP_BANNER, height=110)

if st.session_state["page"] == "🏠 Accueil":
    st.subheader("👋 Bienvenue ! Choisissez votre jeu :")
    c1, c2 = st.columns(2)
    with c1:
        st.info("🐎 **Courses Hippiques (PMU)**\n\nTickets Quinté+, Quarté et Tiercé générés automatiquement.")
        if st.button("🐎 Ouvrir le Générateur PMU →", use_container_width=True, type="primary"):
            st.session_state["page"] = "🐎 Quinté+ PMU"
            st.rerun()
    with c2:
        st.success("⚽ **Football (CoteSport)**\n\nCombinés intelligents selon votre mise et votre gain cible.")
        if st.button("⚽ Ouvrir le Générateur Foot →", use_container_width=True, type="primary"):
            st.session_state["page"] = "⚽ Foot CoteSport"
            st.rerun()
    st.markdown("### 🔥 Série en cours : 5 Jours Consécutifs de Gains !")
    st.success("✅ **17/12 (Vincennes) :** 5/5 chevaux détectés + Bonus 3 !\n\n✅ **16/12 (Vincennes) :** 5/5 chevaux + Tiercé + 4 Bonus 3 !\n\n✅ **15/12 (Pau) :** Quarté Désordre (4/5) validé !")
elif st.session_state["page"] == "🐎 Quinté+ PMU":
    st.subheader("🐎 Générateur Quinté+ & Courses PMU")
    c_d, c_b = st.columns([2, 1])
    pmu_date = c_d.date_input("Date des courses", value=date.today(), key="pmu_date")
    with c_b:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("🔄 Charger les courses", use_container_width=True, type="primary"):
            try:
                races = get_pmu_races(datetime.combine(pmu_date, datetime.min.time()))
                st.session_state["pmu_races"] = races
                if not races: st.warning("Aucune course trouvée.")
            except PMUApiError as exc:
                st.error(str(exc))
    races = st.session_state.get("pmu_races", [])
    if not races:
        st.info("👆 Cliquez sur **« 🔄 Charger les courses »** pour voir le programme.")
    else:
        labels = [("⭐ QUINTÉ+ — " if r.get("is_quinte") else "") + r["label"] for r in races]
        sel_lbl = st.selectbox("1️⃣ Choisissez votre course :", labels, index=get_default_race_index(races))
        sel_race = races[labels.index(sel_lbl)]
        c_t, c_n = st.columns(2)
        bet_type = c_t.selectbox("2️⃣ Type de pari :", ["Quinté+ (5 chevaux)", "Quarté (4 chevaux)", "Tiercé (3 chevaux)"])
        t_cnt = c_n.slider("3️⃣ Nombre de tickets :", 1, 10, 5)
        if st.button("🚀 GÉNÉRER MES TICKETS PMU", use_container_width=True, type="primary"):
            with st.spinner("⏳ Calcul des combinaisons..."):
                try:
                    runners = get_race_participants(sel_race["d"], sel_race["r"], sel_race["c"])
                    runners, _ = enrich_with_turfbzh(runners, sel_race["d"], sel_race["r"], sel_race["c"], hippodrome=sel_race.get("hippodrome"))
                    h_cnt = 3 if bet_type.startswith("Tiercé") else (4 if bet_type.startswith("Quarté") else 5)
                    enr = [{**h, "_race_distance": sel_race.get("distance"), "_race_allocation": sel_race.get("allocation"), "_race_discipline": sel_race.get("discipline"), "_race_hippodrome": sel_race.get("hippodrome")} for h in runners]
                    ranked = rank_pmu_horses(enr)
                    tickets = generate_pmu_tickets(ranked, h_cnt, t_cnt)
                    for idx, tk in enumerate(tickets, 1):
                        names = [str(ranked.loc[ranked["N"] == n, "Cheval"].iloc[0]) for n in tk["chevaux"]]
                        st.success(f"**Ticket #{idx}** ➔ **N° {' - '.join(map(str, tk['chevaux']))}**")
                        st.caption("Chevaux : " + " · ".join(names))
                    st.components.v1.html(TICKET_RESULT_BANNER, height=120)
                except Exception as exc:
                    st.error(f"Erreur : {exc}")

elif st.session_state["page"] == "⚽ Foot CoteSport":
    st.subheader("⚽ Générateur de Combinés Football")
    c1, c2 = st.columns([2, 1])
    m_date = c1.date_input("Date des matchs", date.today())
    with c2:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("🔄 Actualiser Matchs", use_container_width=True):
            sync_day_cache(m_date.isoformat()); st.rerun()
    df_day = pd.DataFrame(load_j(f"cache_matches_{m_date.isoformat()}.json", {}).get("matches", []))
    col1, col2, col3 = st.columns(3)
    stake = col1.number_input("Mise (DH)", 5.0, 5000.0, 10.0, 5.0)
    n_matches = col2.slider("Matchs / Ticket", 2, 10, 3)
    target = col3.number_input("Gain cible (DH)", 20.0, 50000.0, 150.0, 25.0)
    if st.button("🚀 GÉNÉRER MES TICKETS FOOT", use_container_width=True, type="primary"):
        if df_day.empty: st.warning("⚠️ Cliquez d'abord sur **« 🔄 Actualiser Matchs »**.")
        else:
            sel = df_day.sort_values("Conf", ascending=False).head(n_matches)
            req, co, rows = target / max(stake, 1.0), 1.0, []
            for i, r in enumerate(sel.itertuples(), 1):
                need = (req / co) ** (1.0 / (len(sel) - i + 1))
                mo = {k: v for k, v in (getattr(r, "Odds", {}) or {}).items() if k in ["1X", "X2", "12", "+1.5", "GG", "+2.5"] and float(v) > 1.0}
                if not mo: continue
                sm = sorted(mo.keys(), key=lambda k: mo[k])
                bm, bo = sm[0], mo[sm[0]]
                for mn in sm:
                    if mo[mn] >= need * 0.85: bm, bo = mn, mo[mn]; break
                co *= bo
                rows.append({"Heure": r.Kickoff, "Match": r.Match, "Pari": bm, "Cote": round(bo, 2)})
            if rows:
                win = round(co * stake, 2)
                st.success(f"🎫 Gain estimé : **{win} DH** (Cote : **{round(co,2)}x**)")
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                st.session_state.tickets.append({"id": len(st.session_state.tickets)+1, "date": str(m_date), "stake": stake, "win": win, "rows": rows})
                save_j(HIST_FILE, st.session_state.tickets)

elif st.session_state["page"] == "🏆 Gains & Historique":
    st.subheader("🏆 Preuves de Gains (PMU Quinté+)")
    st.dataframe(pd.DataFrame([
        {"Date": "17/12", "Course": "Vincennes", "Arrivée": "10-1-12-4-7", "Résultat": "5/5 + Bonus 3"},
        {"Date": "16/12", "Course": "Vincennes", "Arrivée": "14-4-3-13-9", "Résultat": "5/5 + Tiercé"},
        {"Date": "15/12", "Course": "Pau", "Arrivée": "6-3-4-9-15", "Résultat": "Quarté (4/5)"},
    ]), use_container_width=True, hide_index=True)
    if st.session_state.tickets:
        for tk_i in reversed(st.session_state.tickets[-5:]):
            with st.expander(f"Ticket #{tk_i['id']} | {tk_i['date']} | Gain: {tk_i['win']} DH"):
                st.dataframe(pd.DataFrame(tk_i["rows"]), use_container_width=True, hide_index=True)
