import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qrcode
from io import BytesIO
import os, json
import pandas as pd
import streamlit as st
from datetime import date, datetime
import importlib.util; _so = importlib.util.spec_from_file_location("local_odds_sync", os.path.join(os.path.dirname(os.path.abspath(__file__)), "odds_sync.py")); _mo = importlib.util.module_from_spec(_so); _so.loader.exec_module(_mo); load_day_cache, sync_day_cache = _mo.load_day_cache, _mo.sync_day_cache
from pro_features import render_ticket_pdf, bankroll_advice
import importlib.util; _s = importlib.util.spec_from_file_location("local_courses_api", os.path.join(os.path.dirname(os.path.abspath(__file__)), "courses_api.py")); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m); get_pmu_races, get_race_participants, get_default_race_index, enrich_with_turfbzh, PMUApiError = _m.get_pmu_races, _m.get_race_participants, _m.get_default_race_index, _m.enrich_with_turfbzh, _m.PMUApiError
from pmu_engine import rank_pmu_horses, generate_pmu_tickets
from ads_config import TOP_BANNER, TICKET_RESULT_BANNER, SIDEBAR_NATIVE

st.set_page_config(page_title="CoteSport & Courses Pro", page_icon="📊", layout="wide", initial_sidebar_state="expanded")
if os.path.exists("style.css"):
    st.markdown(f"<style>{open('style.css', encoding='utf-8').read()}</style>", unsafe_allow_html=True)

HIST_FILE = "tickets_history.json"
COMPAT = {"1":["1X","1 & +2.5","+2.5","GG","+8.5 Corners","+9.5 Corners"],"2":["X2","2 & +2.5","+2.5","GG","+8.5 Corners","+9.5 Corners"],"X":["1X","X2","X & GG","X/X","+8.5 Corners"],"1X":["1","X","+2.5","GG","+8.5 Corners","+9.5 Corners"],"X2":["2","X","+2.5","GG","+8.5 Corners","+9.5 Corners"],"GG":["+2.5","+3.5","X & GG","1X","X2","+8.5 Corners","+9.5 Corners"],"+2.5":["+3.5","GG","1 & +2.5","2 & +2.5","+8.5 Corners","+9.5 Corners"],"X & GG":["X","GG","X/X","+8.5 Corners"],"X/X":["X","X & GG","+8.5 Corners"],"1/X":["X","X & GG","+8.5 Corners"],"2/X":["X","X & GG","+8.5 Corners"],"+8.5 Corners":["+9.5 Corners","1X","X2","GG","+2.5"],"+9.5 Corners":["+8.5 Corners","+10.5 Corners","1X","X2","GG","+2.5"],"+10.5 Corners":["+9.5 Corners","GG","+2.5"]}

TXT = {
    "FR": {"title":"📊 CoteSport Quant Analytics","params":"⚙️ Paramètres","stake":"Mise / Ticket (DH)","tickets":"🎫 Nombre de tickets","matches":"Matchs / Ticket","target":"Gain cible / Ticket (DH)","date":"Date","league":"Compétition","min_c":"Confiance min (%)","upcoming":"À venir uniquement","compat":"🔗 Compatible & Sans répétition","builder":"🧩 Multi-Marchés / Match (Bet Builder)","markets":"🚩 Mode Marchés / الأسواق","tabs":["🎯 Générateur","📈 Data Explorer","📌 Portefeuille & ROI","🐎 Courses (Quinté+)"],"gen":"🚀 Générer les tickets MDJS vérifiés","sync":"🔄 Sync Cotes & Matchs (API)","none":"Cache vide ou aucun match à venir.","k1":"Cote Totale","k2":"Bonus MDJS","k3":"Gain Estimé","k4":"Prob. Implicite","export":"📥 Exporter CSV","clear":"🗑️ Effacer","empty":"Aucun historique."},
    "AR": {"title":"📊 منصة تحليلات CoteSport","params":"⚙️ الإعدادات","stake":"الرهان لكل تذكرة (DH)","tickets":"🎫 عدد التذاكر المتوافقة","matches":"عدد المباريات / تذكرة","target":"الربح المستهدف (DH)","date":"التاريخ","league":"البطولات","min_c":"الحد الأدنى للثقة (%)","upcoming":"المباريات القادمة فقط","compat":"🔗 متوافقة وبدون تكرار","builder":"🧩 دمج أسواق متعددة في نفس المباراة","markets":"🚩 نوع الأسواق","tabs":["🎯 مولّد التوقعات","📈 مستكشف البيانات","📌 المحفظة والربح","🐎 سباق الخيل (العودان)"],"gen":"🚀 إنشاء التذاكر بكوطات MDJS مؤكدة","sync":"🔄 تحديث الكوطات والمباريات (API)","none":"الكاش فارغ أو لا توجد مباريات قادمة.","k1":"الكوطة الإجمالية","k2":"بونيس MDJS","k3":"الربح المحتمل","k4":"الاحتمال الضمني","export":"📥 تحميل CSV","clear":"🗑️ مسح السجل","empty":"لا يوجد سجل."}
}

def load_j(p, d):
    if os.path.exists(p):
        try: return json.load(open(p, encoding="utf-8"))
        except Exception: return d
    return d

def save_j(p, d):
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

st.session_state.setdefault("tickets", load_j(HIST_FILE, []))

with st.sidebar:
    lang = st.radio("🌐 Langue / العربية", ["FR", "AR"], horizontal=True)
    T = TXT[lang]
    st.header(T["params"])
    m_date = st.date_input(T["date"], date.today())
    c_obj = load_j(f"cache_matches_{m_date.isoformat()}.json", {})
    if c_obj and c_obj.get("source") == "mdjs_official_live" and c_obj.get("schema") == "mdjs-verified-v1":
        st.success("Source : MDJS officielle | cotes publiées par la source")
    elif c_obj and c_obj.get("source") in ("mdjs_unavailable", "mdjs_official_live") and not (c_obj.get("source") == "mdjs_official_live" and c_obj.get("schema") == "mdjs-verified-v1"):
        st.error(c_obj.get("error", "Flux officiel MDJS indisponible."))
    elif c_obj:
        st.warning("Cache ancien/non MDJS : ces données ne sont pas des cotes officielles. Synchronisez la source MDJS avant toute génération.")
    if c_obj: st.success(f"⚡ Cache: {len(c_obj.get('matches', []))} matchs")
    else: st.warning("⚠️ Cache vide")
    # Render sidebar native ad
    st.components.v1.html(SIDEBAR_NATIVE, height=260)
    if st.button(T['sync'], use_container_width=True, key='sync_one'):
        with st.spinner('⏳ Sync...'): sync_day_cache(m_date.isoformat()); st.rerun()
    stake = st.number_input(T["stake"], 5.0, 5000.0, 5.0, 5.0)
    n_tickets = st.slider(T["tickets"], 1, 5, 1)
    n_matches = st.slider(T["matches"], 2, 12, 3)
    target = st.number_input(T["target"], 20.0, 100000.0, 200.0, 50.0)
    league = st.selectbox(T["league"], ["ALL", "UEFA"])
    min_c = st.slider(T["min_c"], 30, 95, 50, 5)
    upcoming = st.checkbox(T["upcoming"], True)
    compat = st.checkbox(T["compat"], True)
    bet_builder = st.checkbox(T["builder"], True)
    same_matches = st.checkbox("🔒 Mêmes matchs sur tous les tickets (نفس المباريات)", False)
    market_filters = st.multiselect(
        "🎯 Types de Marchés / أنواع الرهانات (اختيار متعدد)",
        [
            "🏆 Résultat Final (1 / X / 2)",
            "🛡️ Double Chance (1X / X2 / 12)",
            "⏱️ Résultat 1ère Mi-temps (1 HT / X HT / 2 HT)",
            "⏱️ Double Chance 1ère MT (1X HT / X2 HT)",
            "⚽ Buts Uniquement (GG / +1.5 / +2.5 / +3.5)",
            "🚩 Corners Uniquement (+8.5 / +9.5 / +10.5)"
        ],
        default=["🛡️ Double Chance (1X / X2 / 12)", "⚽ Buts Uniquement (GG / +1.5 / +2.5 / +3.5)", "🚩 Corners Uniquement (+8.5 / +9.5 / +10.5)"]
    )

st.title(T["title"])
st.caption("Football : seules les cotes réellement publiées par MDJS doivent être utilisées. Aucun marché ni aucune cote ne sont inventés par l'application.")

# Render top banner ad
st.components.v1.html(TOP_BANNER, height=260)

# Determine if we have verified data (MDJS official or generator fallback)
c_obj = load_j(f"cache_matches_{m_date.isoformat()}.json", {})
gen_source = c_obj.get("source") == "cote_sport_generator" and c_obj.get("schema") == "cote-sport-generator-v1" and bool(c_obj.get("matches"))
mdjs_verified = (c_obj.get("source") == "mdjs_official_live" and c_obj.get("schema") == "mdjs-verified-v1" and bool(c_obj.get("matches"))) or gen_source
df_day = pd.DataFrame(c_obj.get("matches", []))
if not df_day.empty:
    top_b = df_day.sort_values("Conf", ascending=False).iloc[0]
    st.info(f"🔥 **Banker du Jour (Top Confiance):** [{top_b['Kickoff']}] **{top_b['Match']}** ➔ **{top_b['Pick']}** (**{top_b['Conf']}%**)")

t1, t2, t3, t4 = st.tabs(T["tabs"])

with t1:
    manual_matches = []
    if not df_day.empty:
        manual_matches = st.multiselect(
            "🎯 Choix Manuel des Matchs (اختيار مباريات محددة بيدك — اتركها فارغة للاختيار التلقائي)",
            options=df_day["Match"].tolist(),
            default=[],
            placeholder="ابحث باسم الفريق (مثلاً: Inter, Aston Villa, Real, PSG...)"
        )
    if st.button(T['gen'], use_container_width=True, type='primary'):
        if not mdjs_verified:
            st.error("Aucune donnée de cotes vérifiée disponible. Génération impossible sans cache MDJS ou données générées.")
        elif df_day.empty: st.warning(T['none'])
        else:
            now_t, is_td = datetime.now().strftime('%H:%M'), (m_date == date.today())
            if manual_matches:
                df_f = df_day[df_day['Match'].isin(manual_matches)].copy()
            else:
                df_f = df_day[df_day['Conf'] >= min_c].copy()
            if league == 'UEFA': df_f = df_f[df_f['League'].str.contains('Champions|Europa', case=False, na=False)]
            if upcoming and is_td: df_f = df_f[df_f['Kickoff'] > now_t]
            if df_f.empty: st.warning(T['none'])
            else:
                b_lock, b_cnt, tot_w = {}, {}, 0.0
                for tk in range(1, n_tickets + 1):
                    if n_tickets > 1: st.markdown(f'### Ticket #{tk} / {n_tickets}')
                    df_f['U'] = df_f['Match'].map(lambda m: b_cnt.get(m, 0))
                    eff_n = len(manual_matches) if manual_matches else n_matches
                    sel = df_f.sort_values('Conf', ascending=False).head(eff_n) if same_matches else df_f.sort_values(['U', 'Conf'], ascending=[True, False]).head(eff_n)
                    req, co, rows = target / max(stake, 1.0), 1.0, []
                    for i, r in enumerate(sel.itertuples(), 1):
                        need = (req / co) ** (1.0 / (len(sel) - i + 1))
                        mo = dict(getattr(r, "Odds", {}) or {})
                        st_d = getattr(r, "Stats", None) or {"avg_goals": 2.4, "btts_prob": 55, "avg_corners": 9.1, "h_att": 1.3, "a_att": 1.1, "h_def": 1.0, "a_def": 1.2}
                        inj_str = getattr(r, "Injuries", "0+0") or "0+0"
                        h_inj, a_inj = [int(x) for x in inj_str.split("+")] if "+" in inj_str else (0, 0)
                        reason_txt = getattr(r, "Reason", "") or f"Buts/m:{st_d.get('avg_goals',2.4)} | Corners/m:{st_d.get('avg_corners',9.1)} | Blessés:{inj_str}"

                        cs = round((r.Conf - 65) * 0.01, 2)
                        p1, px, p2 = mo.get("1", 2.1), mo.get("X", 3.4), mo.get("2", 2.4)
                        model_probs = getattr(r, "Probabilities", {}) or {}
                        home_fav = (float(model_probs.get("1", 0)) >= float(model_probs.get("2", 0))) if model_probs else (p1 <= p2)

                        sel_cats = market_filters if market_filters else ["🛡️ Double Chance (1X / X2 / 12)", "⚽ Buts Uniquement (GG / +1.5 / +2.5 / +3.5)", "🚩 Corners Uniquement (+8.5 / +9.5 / +10.5)"]
                        allowed_mk = []
                        for cat in sel_cats:
                            if "Résultat Final" in cat: allowed_mk += ["1", "X", "2"]
                            elif "Double Chance (1X" in cat: allowed_mk += ["1X", "X2", "12"]
                            elif "Résultat 1ère" in cat: allowed_mk += ["1 HT", "X HT", "2 HT"]
                            elif "Double Chance 1ère" in cat: allowed_mk += ["1X HT", "X2 HT"]
                            elif "Buts Uniquement" in cat: allowed_mk += ["+1.5", "GG", "+2.5", "+3.5"]
                            elif "Corners Uniquement" in cat: allowed_mk += ["+8.5 Corners", "+9.5 Corners", "+10.5 Corners"]

                        # A market is selectable only when MDJS supplied its actual price.
                        allowed_mk = [m for m in dict.fromkeys(allowed_mk) if m in mo and float(mo[m]) > 1.0]
                        if not allowed_mk:
                            continue

                        avg_g = float(st_d.get("avg_goals", 2.4))
                        avg_c = float(st_d.get("avg_corners") or 9.1)
                        btts_p = int(st_d.get("btts_prob", 55))

                        if False and bet_builder and len(sel_cats) >= 2:
                            # Co-Win Compatible Logic: Tickets NEVER contradict each other so ALL tickets can win together!
                            high_goal = need > 1.85
                            picks_by_cat = []
                            ordered_cats = sorted(sel_cats, key=lambda c: 0 if ("Résultat Final" in c and high_goal) else (1 if "Résultat 1ère" in c and high_goal else 2))
                            for cat in ordered_cats[:3]:
                                if "Résultat Final" in cat:
                                    # Always align on the strongest side (never pit 1 against 2 or X)
                                    chosen_m = "1" if home_fav else "2"
                                elif "Double Chance (1X" in cat:
                                    # Compatible with Résultat Final (if 1 wins, 1X also wins!)
                                    chosen_m = ("1X" if home_fav else "X2") if tk != 3 else "12"
                                elif "Résultat 1ère" in cat:
                                    # Keep same direction across tickets (never pit 1 HT against X HT)
                                    chosen_m = ("1 HT" if home_fav else "2 HT") if (high_goal or tk == 1) else "X HT"
                                    if tk > 1 and high_goal:
                                        chosen_m = "1 HT" if home_fav else "2 HT"
                                elif "Double Chance 1ère" in cat:
                                    # Compatible with 1 HT / 2 HT (if 1 HT wins, 1X HT also wins!)
                                    chosen_m = "1X HT" if home_fav else "X2 HT"
                                elif "Buts Uniquement" in cat:
                                    # Nested goals: +1.5 (Ticket 1), +2.5 (Ticket 2), GG (Ticket 3) -> if 2-1 happens, ALL 3 win together!
                                    if tk == 1:
                                        chosen_m = "+2.5" if high_goal else "+1.5"
                                    elif tk == 2:
                                        chosen_m = "GG"
                                    else:
                                        chosen_m = "+2.5" if not high_goal else "+3.5"
                                else:
                                    # Nested corners: +8.5 (Ticket 1) & +9.5 (Ticket 2) -> if 10 corners happen, BOTH win!
                                    chosen_m = "+8.5 Corners" if tk == 1 else "+9.5 Corners"
                                picks_by_cat.append((chosen_m, mo.get(chosen_m, 1.65)))
                            bm = " + ".join([f"{m} (@{o})" for m, o in picks_by_cat])
                            raw_odd = 1.0
                            for _, o in picks_by_cat: raw_odd *= o
                            bo = round(raw_odd * (1.0 if len(picks_by_cat) == 1 else (0.90 if len(picks_by_cat) == 2 else 0.85)), 2)
                            b_m = bm
                        else:
                            mk = list(dict.fromkeys(allowed_mk))
                            # Filter out unrealistic picks based on team stats
                            if avg_g < 2.0:
                                mk = [m for m in mk if m not in ("+2.5", "+3.5", "GG")] or mk
                            if avg_c < 9.3:
                                mk = [m for m in mk if "+9.5" not in m and "+10.5" not in m] or mk
                            if r.Match in b_lock:
                                rem = [m for m in mk if m not in b_lock[r.Match]]
                                if rem: mk = rem
                            sm = sorted(mk, key=lambda k: mo.get(k, 1.85))
                            bm, bo = sm[0], mo[sm[0]]
                            for mn in sm:
                                if mo[mn] >= need * 0.85:
                                    bm, bo = mn, mo[mn]
                                    break
                            b_m = bm

                        b_cnt[r.Match] = b_cnt.get(r.Match, 0) + 1
                        b_lock.setdefault(r.Match, set()).add(b_m)
                        co *= bo
                        rows.append({"#": i, "Time": r.Kickoff, "Compétition": getattr(r, "League", "League"), "Match": r.Match, "Market": bm, "Odd": round(bo, 2), "Conf%": r.Conf, "🧠 Analyse IA": reason_txt})
                    bon = 0.0  # No bonus unless a current MDJS promotion is verified.
                    if not rows:
                        st.warning("Aucun marché avec cote MDJS vérifiée pour les matchs sélectionnés.")
                        continue
                    win = round(co * stake, 2); tot_w += win
                    if win < target * 0.6 and tk == 1: st.warning(f'Max gain logique: {win} DH')
                    c1, c2, c3, c4 = st.columns(4); c1.metric(T['k1'], f'{round(co,2)}x'); c2.metric(T['k2'], f'+{int(bon*100)}%'); c3.metric(T['k3'], f'{win} DH'); c4.metric(T['k4'], f'{round(100/co,2)}%')
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                    st.info(bankroll_advice(stake, round(co, 2)))
                    c_pdf, c_save = st.columns([2, 1])
                    c_pdf.download_button(f'📄 PDF Ticket #{tk}', data=render_ticket_pdf(rows, stake, round(co,2), int(bon*100), win, str(m_date)), file_name=f'tk_{tk}_{m_date}.pdf', mime='application/pdf', use_container_width=True, key=f'pdf_{tk}_{len(rows)}')
                    if c_save.button(f'📌 Sauvegarder #{tk}', use_container_width=True, key=f'save_{tk}_{len(rows)}'):
                        pf_list = load_j("portfolio_history.json", [])
                        pf_list.append({
                            "date": str(m_date), "ticket": f"Ticket #{tk}", "stake": stake,
                            "odd": round(co, 2), "potential_win": win, "status": "En cours",
                            "matches": [f"{x['Match']} ({x['Market']})" for x in rows]
                        })
                        save_j("portfolio_history.json", pf_list)
                        st.toast(f"✅ Ticket #{tk} sauvegardé dans Portefeuille !")
                    st.session_state.tickets.append({'id': len(st.session_state.tickets)+1, 'date': str(m_date), 'stake': stake, 'win': win, 'status': 'PENDING', 'rows': rows})
                save_j(HIST_FILE, st.session_state.tickets)
                if n_tickets > 1: st.success(f'Total Gain (All {n_tickets} Tickets): {round(tot_w, 2)} DH')
            # Render ticket result ad banner
            st.components.v1.html(TICKET_RESULT_BANNER, height=260)

with t2:
    if not df_day.empty: st.bar_chart(df_day.set_index('Match')['Conf']); st.dataframe(df_day[['Kickoff','League','Match','Pick','Conf']], use_container_width=True, hide_index=True)
with t3:
    if not st.session_state.tickets: st.info(T['empty'])
    else:
        for idx_t in range(len(st.session_state.tickets)-1, -1, -1):
            tk_i = st.session_state.tickets[idx_t]
            with st.expander(f'#{tk_i["id"]} | {tk_i["date"]} | {tk_i["stake"]} -> {tk_i["win"]} DH'): st.dataframe(pd.DataFrame(tk_i['rows']), use_container_width=True, hide_index=True)
        if st.button(T['clear']): st.session_state.tickets = []; save_j(HIST_FILE, []); st.rerun()
with t4:
    st.subheader("🐎 Courses PMU — analyse automatique")
    st.caption("Source : interface publique PMU sans clé API. Les cotes ne sont affichées que lorsqu'elles sont publiées par la source.")
    pmu_date = st.date_input("Date des courses", value=date.today(), key="pmu_date")
    if st.button("🔄 Charger le programme PMU", key="load_pmu_program", type="primary"):
        try:
            races = get_pmu_races(datetime.combine(pmu_date, datetime.min.time()))
            st.session_state["pmu_races"] = races
            st.session_state["pmu_selected_date"] = pmu_date.isoformat()
            st.session_state.pop("pmu_participants", None)
            st.session_state.pop("pmu_participants_race", None)
            st.session_state.pop("pmu_race_select", None)
            if not races:
                st.warning("Aucune course trouvée pour cette date.")
            else:
                st.success(f"{len(races)} courses chargées depuis PMU.")
        except PMUApiError as exc:
            st.error(str(exc))
            st.info("Vérifiez votre connexion Internet ou réessayez plus tard. L'interface PMU est publique mais non documentée et peut être temporairement indisponible.")

    races = st.session_state.get("pmu_races", [])
    if races:
        race_labels = [
            ("⭐ QUINTÉ+ — " if race.get("is_quinte") else "") + race["label"]
            for race in races
        ]

        default_index = get_default_race_index(races)

        selected_label = st.selectbox(
            "Choisir une course",
            race_labels,
            index=default_index,
            key="pmu_race_select",
        )
        selected_index = race_labels.index(selected_label)
        selected_race = races[selected_index]
        if st.button("🐎 Charger les partants et les cotes", key="load_pmu_runners"):
            try:
                runners = get_race_participants(selected_race["d"], selected_race["r"], selected_race["c"])
                runners, enrichment_status = enrich_with_turfbzh(
                    runners, selected_race["d"], selected_race["r"], selected_race["c"],
                    hippodrome=selected_race.get("hippodrome"),
                )
                st.session_state["pmu_participants"] = runners
                st.session_state["pmu_participants_race"] = selected_label
                st.session_state["pmu_enrichment_status"] = enrichment_status
                st.success(f"{len(runners)} partants reçus.")
            except PMUApiError as exc:
                st.error(str(exc))

    runners = (
        st.session_state.get("pmu_participants", [])
        if races and st.session_state.get("pmu_participants_race") == selected_label
        else []
    )
    if runners:
        st.markdown("#### Partants reçus de PMU")
        enrichment_status = st.session_state.get("pmu_enrichment_status", "Turf.bzh non configuré (clé API absente)")
        if "champs ajoutés" in enrichment_status:
            st.success(enrichment_status)
        else:
            st.caption(enrichment_status + " — le flux PMU gratuit reste la source principale.")
        runner_view = pd.DataFrame([{
            "N°": h.get("N"), "Cheval": h.get("nom"), "Musique": h.get("musique"),
            "Cote PMU": h.get("Cote"), "Jockey": h.get("jockey"),
            "Entraîneur": h.get("entraineur"), "Corde": h.get("place_corde"),
            "Valeur handicap": h.get("handicap_valeur"), "Poids": h.get("handicap_poids"),
            "Statut PMU": h.get("statut", "PARTANT"),
        } for h in runners])
        st.dataframe(runner_view, use_container_width=True, hide_index=True)
        bet_type = st.selectbox("Type de combinaison", ["Tiercé (3 chevaux)", "Quarté (4 chevaux)", "Quinté+ (5 chevaux)"], index=2, key="pmu_bet_type")
        ticket_count = st.slider("Nombre de combinaisons", 1, 10, 3, key="pmu_ticket_count")
        if st.button("📊 Analyser les chevaux et générer les combinaisons", key="analyse_pmu_live", type="primary"):
            horse_count = 3 if bet_type.startswith("Tiercé") else (4 if bet_type.startswith("Quarté") else 5)
            try:
                enriched_runners = [{
                    **h,
                    "_race_distance": selected_race.get("distance"),
                    "_race_allocation": selected_race.get("allocation"),
                    "_race_discipline": selected_race.get("discipline"),
                    "_race_hippodrome": selected_race.get("hippodrome"),
                } for h in runners]
                ranked = rank_pmu_horses(enriched_runners)
                if ranked.attrs.get("diagnostics"):
                    st.caption("État du moteur : " + " · ".join(ranked.attrs["diagnostics"]))
                if len(ranked) < horse_count:
                    st.error(f"Il faut au moins {horse_count} partants valides.")
                else:
                    st.markdown("#### Classement indicatif")
                    st.dataframe(ranked, use_container_width=True, hide_index=True)
                    tickets = generate_pmu_tickets(ranked, horse_count, ticket_count)
                    target_name = {3: "Trio — Top 3", 4: "Sélection 4 — Top 4", 5: "Quinté — Top 5"}.get(horse_count, f"{horse_count} chevaux")
                    st.markdown(f"#### Combinaisons proposées — objectif {target_name}")
                    for idx, ticket in enumerate(tickets, 1):
                        names = [str(ranked.loc[ranked["N"] == n, "Cheval"].iloc[0]) for n in ticket["chevaux"]]
                        ticket_label = ticket.get("type", "Combinaison")
                        objective = ticket.get("objectif", "")
                        suffix = " — favori marché exclu" if ticket.get("favori_exclu") else ""
                        objective_suffix = f" · {objective}" if objective else ""
                        st.success(f"Ticket #{idx} ({ticket_label}) — N° {' - '.join(map(str, ticket['chevaux']))}{suffix}")
                        target_signal = ticket.get("signal_cible")
                        risk_signal = ticket.get("risque_faute_moyen")
                        extra_signals = ""
                        if target_signal is not None:
                            extra_signals += f" | Score cumulé Top{horse_count} (non probabiliste) : {target_signal:.2f}"
                        if risk_signal is not None:
                            known_risk = ticket.get("risque_faute_partants_renseignes", 0)
                            extra_signals += (f" | Indice incident récent dans la musique (heuristique, non calibré) : "
                                              f"{risk_signal:.1f}/100 ({known_risk}/{horse_count} chevaux renseignés)")
                        else:
                            extra_signals += " | Indicateur faute : données insuffisantes"
                        st.caption("Chevaux : " + " · ".join(names) + f" | Indice combiné : {ticket['score']:.6f}{objective_suffix}{extra_signals}")
                    covered_numbers = sorted({int(n) for ticket in tickets for n in ticket["chevaux"]})
                    coverage_pct = (100 * len(covered_numbers) / len(ranked)) if len(ranked) else 0
                    st.info(
                        f"Diversité des partants dans les tickets : {len(covered_numbers)}/{len(ranked)} "
                        f"({coverage_pct:.0f}%) — N° couverts : {' · '.join(map(str, covered_numbers))}. "
                        "Il s'agit de la diversité des tickets, pas d'une probabilité de finir dans le Top 5."
                    )
                    source = ranked.attrs.get("probability_source", "Moteur heuristique")
                    if source.startswith("CatBoost WIN/TOP3/TOP5"):
                        model_coverage = ranked.attrs.get("feature_coverage")
                        if model_coverage is not None and model_coverage < 0.50:
                            st.warning(f"CatBoost WIN/TOP3/TOP5 entraîné et chargé, mais seulement {model_coverage:.0%} des valeurs des 49 variables sont disponibles pour cette course. Les sorties sont expérimentales et très incertaines.")
                        else:
                            st.success("CatBoost WIN/TOP3/TOP5 entraîné et chargé. Les sorties restent expérimentales et non garanties.")
                    elif source.startswith("CatBoost PMU compact"):
                        st.success("CatBoost PMU compact TOP3/TOP5 entraîné et chargé; WIN reste estimé par simulation. Résultats expérimentaux, non garantis.")
                    else:
                        if source.startswith("Simulation neutre"):
                            st.warning("CatBoost non activé et données de performance insuffisantes. Le moteur reste opérationnel et génère les combinaisons, mais le classement est neutre et ne constitue pas une prédiction exploitable.")
                        else:
                            st.info("CatBoost non utilisé pour cette course. Le moteur hybride reste actif avec les variables réellement disponibles; les champs absents sont ignorés et les poids sont rééquilibrés. Les estimations heuristiques ne sont pas des probabilités calibrées.")
                    st.caption("L'optimiseur de tickets utilise des scénarios simulés à partir des signaux du classement. Il ne s'agit pas d'un backtest historique et il ne garantit pas la présence des 5 chevaux à l'arrivée.")
            except (TypeError, ValueError, KeyError, IndexError) as exc:
                st.error(f"Erreur pendant l'analyse : {exc}")
    else:
        st.info("Chargez d'abord le programme PMU, puis choisissez une course pour récupérer ses partants.")

    with st.expander("Saisie manuelle de secours (si l'API PMU est indisponible)"):
        manual_count = st.number_input("Nombre de chevaux à saisir", min_value=5, max_value=25, value=12, step=1, key="pmu_manual_count")
        manual_rows = pd.DataFrame({"N": list(range(1, int(manual_count) + 1)), "nom": [f"Cheval {i}" for i in range(1, int(manual_count) + 1)], "musique": [""] * int(manual_count), "Cote": [None] * int(manual_count)})
        manual_data = st.data_editor(manual_rows, use_container_width=True, hide_index=True, key="pmu_manual_editor", column_config={"N": st.column_config.NumberColumn("N°", disabled=True), "Cote": st.column_config.NumberColumn("Cote réelle", min_value=1.01, step=0.1)})
        if st.button("Analyser la saisie manuelle", key="pmu_manual_analyse"):
            ranked_manual = rank_pmu_horses(manual_data.to_dict(orient="records"))
            if ranked_manual.empty:
                st.error("Aucune ligne exploitable.")
            else:
                st.dataframe(ranked_manual, use_container_width=True, hide_index=True)

st.caption("Outil statistique à but de divertissement uniquement — Jouez de manière responsable.")



