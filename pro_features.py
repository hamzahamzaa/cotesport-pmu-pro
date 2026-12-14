from fpdf import FPDF

def render_ticket_pdf(ticket_rows, stake, total_odd, bonus_pct, est_win, date_str) -> bytes:
    h = 95 + len(ticket_rows) * 24
    pdf = FPDF(unit="mm", format=(80, h))
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Header
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 80, 22, "F")
    pdf.set_text_color(16, 185, 129)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_xy(0, 4)
    pdf.cell(80, 6, "COTESPORT QUANT PRO", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(226, 232, 240)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(80, 5, f"Date: {date_str}  |  Multiple ({len(ticket_rows)} Matchs)", align="C", new_x="LMARGIN", new_y="NEXT")

    # Matches List
    y = 26
    for r in ticket_rows:
        pdf.set_draw_color(203, 213, 225)
        pdf.set_fill_color(248, 250, 252)
        pdf.rect(4, y, 72, 20, "DF")

        match_clean = str(r["Match"])[:34]
        pdf.set_xy(6, y + 2)
        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(68, 5, f"{r['#']}. [{r['Time']}] {match_clean[:34]}", new_x="LMARGIN", new_y="NEXT")

        pdf.set_xy(6, y + 8)
        pdf.set_text_color(5, 150, 105)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(42, 5, f"Pronostic: {r['Market']}")
        pdf.set_text_color(30, 41, 59)
        pdf.cell(26, 5, f"Cote: @{r['Odd']}", align="R")

        pdf.set_xy(6, y + 14)
        pdf.set_text_color(100, 116, 139)
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(68, 4, f"Confiance IA: {r['Conf%']}%  |  Source: {'Real API' if 'Real' in str(r.get('Source','')) else 'Est.'}")
        y += 23

    # Totals Box
    y += 2
    pdf.set_fill_color(241, 245, 249)
    pdf.rect(4, y, 72, 26, "F")
    pdf.set_xy(6, y + 2)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(40, 5, "Mise totale :")
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(28, 5, f"{stake:.2f} DH", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(6)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(40, 5, f"Cote Totale (+{bonus_pct}% Bonus) :")
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(28, 5, f"{total_odd:.2f}x", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_xy(6, y + 14)
    pdf.set_text_color(5, 150, 105)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(68, 8, f"GAIN POTENTIEL: {est_win:.2f} DH", align="C", new_x="LMARGIN", new_y="NEXT")

    # Footer
    pdf.set_xy(4, y + 28)
    pdf.set_text_color(100, 116, 139)
    pdf.set_font("Helvetica", "I", 7)
    pdf.cell(72, 4, "Aide statistique uniquement - Jouez responsable (-18)", align="C")

    return bytes(pdf.output())

def bankroll_advice(stake, total_odd):
    if total_odd <= 5.0:
        return "🛡️ Risque Faible : Mise conseillée 15% à 20% de votre budget hebdomadaire."
    elif total_odd <= 25.0:
        return "⚖️ Risque Modéré : Mise conseillée 5% à 10% de votre budget."
    return "🚀 Haut Risque (Jackpot) : Mise conseillée 1% à 3% max (5 à 10 DH)."
