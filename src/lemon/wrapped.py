import json
from datetime import datetime, timedelta
from pathlib import Path
from getGamesImages import *

ALIAS = {"BeamMP": "BeamNG.drive"}

MONTH = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin",
        "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]
NIGHT_START, NIGHT_END = 22, 6
GAMES_WITH_IMAGE = 5

def getGameImage(name):
    appId = getSteamAppId(name)
    uri = getGameImages(appId)[0]["url"]
    data = imageUrlToBase64(uri)
    return data


def getGlobalImages():
    return {"grain": "",
            "owl": "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2MDAgNjAwIiBwcmVzZXJ2ZUFzcGVjdFJhdGlvPSJ4TWlkWU1pZCBzbGljZSI+PHJlY3Qgd2lkdGg9IjYwMCIgaGVpZ2h0PSI2MDAiIGZpbGw9IiMyMzEwNmIiLz48Y2lyY2xlIGN4PSI0NzAiIGN5PSIxMjAiIHI9IjcwIiBmaWxsPSIjZmZmM2EwIi8+PGNpcmNsZSBjeD0iNTAwIiBjeT0iMTAwIiByPSI2MiIgZmlsbD0iIzIzMTA2YiIvPjxlbGxpcHNlIGN4PSIzMDAiIGN5PSIzNTAiIHJ4PSIxNzAiIHJ5PSIxOTUiIGZpbGw9IiNmZmUzM2QiLz48cGF0aCBkPSJNMTYwIDI1MEwxNTAgMTEwIDI2MCAxODBNNDQwIDI1MEw0NTAgMTEwIDM0MCAxODAiIGZpbGw9IiNmZmUzM2QiLz48ZyBmaWxsPSIjZmZmIiBzdHJva2U9IiNmZjRmYTMiIHN0cm9rZS13aWR0aD0iMTgiPjxjaXJjbGUgY3g9IjIzMCIgY3k9IjI5MCIgcj0iNjIiLz48Y2lyY2xlIGN4PSIzNzAiIGN5PSIyOTAiIHI9IjYyIi8+PC9nPjxjaXJjbGUgY3g9IjIzOCIgY3k9IjI5NiIgcj0iMjUiLz48Y2lyY2xlIGN4PSIzNjIiIGN5PSIyOTYiIHI9IjI1Ii8+PHBhdGggZD0iTTI3MiAzNTVoNTZsLTI4IDQ1eiIgZmlsbD0iI2ZmN2ExYSIvPjxwYXRoIGQ9Ik0xMzAgMzAwUTE0MCA4MCAzMDAgOTBUNDcwIDMwMCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMjhlMGU4IiBzdHJva2Utd2lkdGg9IjI4Ii8+PHJlY3QgeD0iMTAwIiB5PSIyNzAiIHdpZHRoPSI1NSIgaGVpZ2h0PSIxMDUiIHJ4PSIyNSIgZmlsbD0iIzI4ZTBlOCIvPjxyZWN0IHg9IjQ0NSIgeT0iMjcwIiB3aWR0aD0iNTUiIGhlaWdodD0iMTA1IiByeD0iMjUiIGZpbGw9IiMyOGUwZTgiLz48cmVjdCB4PSIyMTUiIHk9IjQ0NSIgd2lkdGg9IjE3MCIgaGVpZ2h0PSI4MCIgcng9IjQwIiBmaWxsPSIjOGIyY2Y1Ii8+PHBhdGggZD0iTTI1MCA0ODVoNDBtLTIwLTIwdjQwIiBzdHJva2U9IiNmZmYiIHN0cm9rZS13aWR0aD0iMTEiLz48Y2lyY2xlIGN4PSIzNDUiIGN5PSI0ODUiIHI9IjE0IiBmaWxsPSIjZmZmIi8+PC9zdmc+",
            "intro": "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2MDAgNjAwIiBwcmVzZXJ2ZUFzcGVjdFJhdGlvPSJ4TWlkWU1pZCBzbGljZSI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJnIiB4Mj0iMSIgeTI9IjEiPjxzdG9wIHN0b3AtY29sb3I9IiM4YjJjZjUiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiNmZjdhMWEiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48cmVjdCB3aWR0aD0iNjAwIiBoZWlnaHQ9IjYwMCIgZmlsbD0idXJsKCNnKSIvPjxjaXJjbGUgY3g9IjQ2OSIgY3k9IjI5NiIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjI1MSIgY3k9IjE0NCIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjEzMSIgY3k9IjE3OCIgcj0iMyIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjQ1MSIgY3k9IjE0IiByPSIyIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNjAiIGN5PSIxMDMiIHI9IjQiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1NCIgY3k9IjkwIiByPSIzIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMTE2IiBjeT0iMTI4IiByPSIzIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMTQ4IiBjeT0iMjYyIiByPSIxIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNDE3IiBjeT0iMjUiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIzNDMiIGN5PSIxMTYiIHI9IjIiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIzMTciIGN5PSI4MyIgcj0iMyIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjI5OCIgY3k9IjIzNiIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjYwMCIgY3k9IjEwNyIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjQ0MyIgY3k9IjI2NCIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjE3NCIgY3k9IjI5OCIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjU5OSIgY3k9IjQiIHI9IjEiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI0NzgiIGN5PSIzMTMiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIxMTQiIGN5PSI5NyIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjQ3MiIgY3k9IjIzMiIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjQ4MiIgY3k9IjE2OSIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjI5MSIgY3k9IjI3MyIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjcxIiBjeT0iMTkiIHI9IjIiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIzOTQiIGN5PSI5NSIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjExMCIgY3k9IjIxMiIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjE5IiBjeT0iMjE0IiByPSI0IiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNTMxIiBjeT0iMTIzIiByPSIyIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNDUwIiBjeT0iOTkiIHI9IjIiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIxNjMiIGN5PSIxNTYiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIzNTEiIGN5PSIyMzAiIHI9IjE1MCIgZmlsbD0iI2ZmZTMzZCIvPjxwYXRoIGQ9Ik0wIDMwMFExNTAgMTkwIDMwMCAzMDBUNjAwIDMwMFY2MDBIMFoiIGZpbGw9IiM4YjJjZjUiLz48cGF0aCBkPSJNMCAzNzVRMTUwIDI2NSAzMDAgMzc1VDYwMCAzNzVWNjAwSDBaIiBmaWxsPSIjMTYwOTNmIi8+PHBhdGggZD0iTTAgNDUwUTE1MCAzNDAgMzAwIDQ1MFQ2MDAgNDUwVjYwMEgwWiIgZmlsbD0iI2ZmZTMzZCIvPjxwYXRoIGQ9Ik0wIDUyNVExNTAgNDE1IDMwMCA1MjVUNjAwIDUyNVY2MDBIMFoiIGZpbGw9IiNmZjdhMWEiLz48L3N2Zz4",
            "gaming": "",
            "final": "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2MDAgNjAwIiBwcmVzZXJ2ZUFzcGVjdFJhdGlvPSJ4TWlkWU1pZCBzbGljZSI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJnIiB4Mj0iMSIgeTI9IjEiPjxzdG9wIHN0b3AtY29sb3I9IiMxYjJjYzEiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM4YjJjZjUiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48cmVjdCB3aWR0aD0iNjAwIiBoZWlnaHQ9IjYwMCIgZmlsbD0idXJsKCNnKSIvPjxjaXJjbGUgY3g9IjM5IiBjeT0iMTQ2IiByPSIyIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNDczIiBjeT0iMTg5IiByPSIxIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNDY0IiBjeT0iMzA2IiByPSI0IiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMTkiIGN5PSIyNjMiIHI9IjQiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1OTAiIGN5PSIxOTAiIHI9IjQiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI0MDMiIGN5PSI5MCIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjEwOSIgY3k9IjYzIiByPSI0IiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMTU3IiBjeT0iNDkiIHI9IjIiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1MjQiIGN5PSIyNTMiIHI9IjIiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIzOTYiIGN5PSIzMDUiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1ODgiIGN5PSI5MyIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjY1IiBjeT0iMjUiIHI9IjEiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSIxOTEiIGN5PSIzMSIgcj0iMiIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjMwMyIgY3k9IjE0MCIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjUzNCIgY3k9IjMxOSIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjU5OCIgY3k9IjMxIiByPSIxIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNDY4IiBjeT0iMTY5IiByPSIzIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNTQxIiBjeT0iMjI0IiByPSIyIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iMTI5IiBjeT0iNDEiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1MSIgY3k9IjMwMiIgcj0iMyIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjM3NiIgY3k9Ijk1IiByPSIxIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iNTY1IiBjeT0iNTgiIHI9IjMiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI1MDYiIGN5PSIxODUiIHI9IjQiIGZpbGw9IiNmZmYiLz48Y2lyY2xlIGN4PSI0MiIgY3k9IjI0MiIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9Ijg1IiBjeT0iMTgzIiByPSIyIiBmaWxsPSIjZmZmIi8+PGNpcmNsZSBjeD0iODgiIGN5PSI3OCIgcj0iMyIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjExMSIgY3k9IjI3NCIgcj0iNCIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjQ1MyIgY3k9IjMwMCIgcj0iMSIgZmlsbD0iI2ZmZiIvPjxjaXJjbGUgY3g9IjIxNyIgY3k9IjIzMCIgcj0iMTUwIiBmaWxsPSIjZmY3YTFhIi8+PHBhdGggZD0iTTAgNDUwTDE1MCAyNTAgMjYwIDQwMCA0MjAgMjAwIDYwMCA0MzBWNjAwSDBaIiBmaWxsPSIjOGIyY2Y1Ii8+PHBhdGggZD0iTTAgNTIwTDIwMCAzNDAgMzUwIDUwMCA0NzAgMzkwIDYwMCA0OTBWNjAwSDBaIiBmaWxsPSIjMTYwOTNmIi8+PC9zdmc+"
            }


def _merge(intervalles):
    """Fusionne les intervalles (début, fin) qui se chevauchent."""
    resultat = []
    for debut, fin in sorted(intervalles):
        if resultat and debut <= resultat[-1][1]:
            resultat[-1][1] = max(resultat[-1][1], fin)
        else:
            resultat.append([debut, fin])
    return resultat


def _perHour(debut, fin):
    """Découpe un intervalle à chaque changement d'heure : (début, secondes)."""
    while debut < fin:
        suivant = debut.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        borne = min(suivant, fin)
        yield debut, (borne - debut).total_seconds()
        debut = borne


def generateAppData(jsonPath, year=2026, exclude=None):
    if exclude is None:
        exclude = []

    inputData = json.loads(Path(jsonPath).read_text(encoding="utf-8-sig"))

    # 1. Group sessions by game
    sessions = {}
    for entry in inputData:
        if entry["name"] in exclude or not entry["selected"]:
            continue

        name = ALIAS.get(entry["name"], entry["name"])

        for session in entry.get("sessions", []):
            start = datetime.fromisoformat(session["start"])
            end = datetime.fromisoformat(session["end"])

            # Keep only the portion within the requested year
            start = max(start, datetime(year, 1, 1, tzinfo=start.tzinfo))
            end = min(end, datetime(year + 1, 1, 1, tzinfo=end.tzinfo))

            if start < end:
                sessions.setdefault(name, []).append((start, end))

    games = []
    longestSession = total = night = 0.0

    for name, intervals in sessions.items():
        months = [0.0] * 12

        for start, end in _merge(intervals):
            longestSession = max(
                longestSession,
                (end - start).total_seconds()
            )

            for instant, seconds in _perHour(start, end):
                months[instant.month - 1] += seconds
                total += seconds

                if instant.hour >= NIGHT_START or instant.hour < NIGHT_END:
                    night += seconds

        games.append((sum(months), name, [round(month / 3600) for month in months]))

    # 3. Sort by playtime and add images
    games.sort(key=lambda game: game[0], reverse=True)

    gameList = []
    for rank, (_, name, hours) in enumerate(games):
        game = {"name": name, "monthlyHours": hours}

        if rank < GAMES_WITH_IMAGE:
            game["image"] = getGameImage(name)

        gameList.append(game)

    appData = {
        "year": year,
        "longestSessionHours": round(longestSession / 3600, 1),
        "nightShare": round(100 * night / total) if total else 0,
        "monthLabels": MONTH,
        "games": gameList,
        "images": getGlobalImages(),
    }

    content = json.dumps(appData, ensure_ascii=False, indent=2)
    return f"const appData = {content};\n".encode("utf-8")

if __name__ == "__main__":
    print(generateAppData(r"C:\Users\rosem\AppData\Roaming\Lemon\games.json", year=2025))