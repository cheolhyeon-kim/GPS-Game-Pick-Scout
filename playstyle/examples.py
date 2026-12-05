"""Example profiles for "Fill with an example profile".

These are made-up gamers written by hand — not records of real users from any dataset — so the
repository ships no personal play data. Each profile is a list of (game title, total hours,
hours in the last two weeks). `scripts/train.py` resolves the titles to Steam appids and writes
`artifacts/sample_users.json`; a title that is not in the game table is skipped.

One profile per character line, spread over the three classes.
"""
from __future__ import annotations

EXAMPLES: list[dict] = [
    {"name": "Weekend shooter", "games": [
        ("Team Fortress 2", 120, 4), ("Counter-Strike: Global Offensive", 90, 6), ("Left 4 Dead 2", 40, 0),
        ("Warframe", 25, 0), ("Killing Floor", 15, 0), ("Portal 2", 10, 0), ("Terraria", 6, 0)]},
    {"name": "Open-world RPG fan", "games": [
        ("The Elder Scrolls V: Skyrim", 180, 3), ("Fallout 4", 120, 8), ("The Witcher 3: Wild Hunt", 90, 0),
        ("Fallout 3: Game of the Year Edition", 40, 0), ("Undertale", 12, 0), ("Team Fortress 2", 10, 0)]},
    {"name": "Story seeker", "games": [
        ("The Walking Dead", 12, 0), ("The Wolf Among Us", 9, 0), ("Tales from the Borderlands", 10, 0),
        ("Papers, Please", 6, 0), ("The Stanley Parable", 3, 0), ("Subnautica", 25, 5),
        ("Counter-Strike: Global Offensive", 5, 0)]},
    {"name": "One-more-turn strategist", "games": [
        ("Sid Meier's Civilization® V", 600, 10), ("XCOM: Enemy Unknown", 120, 0), ("Age of Empires II HD", 90, 0),
        ("Total War™: ROME II - Emperor Edition", 80, 0), ("XCOM® 2", 60, 4), ("Left 4 Dead 2", 20, 0)]},
    {"name": "Sandbox builder", "games": [
        ("Garry's Mod", 150, 2), ("Kerbal Space Program", 120, 6), ("Euro Truck Simulator 2", 80, 0),
        ("The Sims™ 3", 30, 0), ("Besiege", 20, 0), ("Counter-Strike: Global Offensive", 15, 0)]},
    {"name": "Coffee-break gamer", "games": [
        ("AdVenture Capitalist", 9, 1), ("Goat Simulator", 4, 0), ("Little Inferno", 3, 0), ("LYNE", 3, 0),
        ("Poker Night at the Inventory", 2, 0), ("Golf With Your Friends", 3, 2), ("Portal 2", 6, 0)]},
    {"name": "Track-day racer", "games": [
        ("Rocket League®", 80, 6), ("TrackMania Nations Forever", 20, 0), ("GRID 2", 15, 0),
        ("Burnout Paradise: The Ultimate Box", 10, 0), ("SpeedRunners", 10, 0), ("Team Fortress 2", 12, 0)]},
    {"name": "Online raid leader", "games": [
        ("PlanetSide 2", 150, 6), ("War Thunder", 120, 0), ("ARK: Survival Evolved", 100, 4), ("Path of Exile", 80, 0),
        ("DayZ", 60, 0), ("Rust", 40, 0), ("Realm of the Mad God", 30, 0)]},
]
