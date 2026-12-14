"""Interface de réservation CoteSport.

L'automatisation réelle de placement n'est pas disponible dans cette version.
Ce module refuse donc de simuler une réservation ou de fabriquer un code ticket.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List


@dataclass
class BookingResult:
    success: bool
    booking_code: str = ""
    message: str = ""
    barcode_path: str = ""
    ticket_url: str = ""


@dataclass
class Pick:
    match_label: str
    competition: str
    kickoff: str
    pick_label: str
    confidence: float
    stake: float


class CotesportBooking:
    def __init__(self, headless: bool = False, stake: float = 5.0):
        self.headless = headless
        self.stake = stake

    def place_bets(self, picks: List[Pick]) -> BookingResult:
        if not picks:
            return BookingResult(False, message="Aucune sélection fournie ; aucun pari n'a été placé.")
        return BookingResult(
            success=False,
            booking_code="",
            message=(
                "La réservation automatique sur CoteSport n'est pas implémentée. "
                "Aucun pari n'a été placé et aucun code de réservation n'a été généré. "
                "Vérifiez et saisissez vous-même votre ticket sur le site officiel."
            ),
        )


def run_booking_flow(picks: List[Pick], stake: float = 5.0, headless: bool = False) -> BookingResult:
    return CotesportBooking(headless=headless, stake=stake).place_bets(picks)
