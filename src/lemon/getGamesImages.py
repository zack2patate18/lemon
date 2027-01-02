import requests
import keyring
import base64

baseUrl = "https://www.steamgriddb.com/api/v2"
appName = ""

def getHeaders():
    apiKey = keyring.get_password(appName, "SteamGridDB")

    if not apiKey:
        raise ValueError("SteamGridDB API key is missing")

    return {"Authorization": f"Bearer {apiKey}"}

def setAppName(name):
    global appName
    appName = name

def getGameInfo(appId):
    response = requests.get(
        f"{baseUrl}/games/steam/{appId}",
        headers=getHeaders(),
        timeout=10
    )

    response.raise_for_status()
    data = response.json()

    if not data["success"] or not data["data"]:
        return None

    return data["data"]

def getGameLogo(appId):
    images = getGameImages(appId, "logos")
    return images[0]["url"] if images else None

def getSteamAppId(gameName):
    if not gameName or not isinstance(gameName, str):
        return None

    url = "https://store.steampowered.com/api/storesearch/"

    try:
        response = requests.get(
            url,
            params={
                "term": gameName,
                "l": "english",
                "cc": "US"
            },
            timeout=10
        )
        response.raise_for_status()

        items = response.json().get("items", [])

        normalizedName = gameName.strip().casefold()

        for item in items:
            resultName = item.get("name", "").strip().casefold()

            if resultName == normalizedName:
                return item.get("id")

    except (requests.RequestException, ValueError):
        return None

    return None

def getGameImages(appId, imageType="grids"):
    if imageType not in ("grids", "logos", "heroes", "icons"):
        raise ValueError("Invalid image type")

    response = requests.get(
        f"{baseUrl}/{imageType}/steam/{appId}",
        headers=getHeaders(),
        timeout=10
    )

    if response.status_code == 404:
        return []

    response.raise_for_status()
    data = response.json()

    if not data["success"]:
        return []

    return data["data"]

def imageUrlToBase64(url):
    response = requests.get(url, timeout=15)
    response.raise_for_status()

    imageData = base64.b64encode(response.content).decode("utf-8")
    contentType = response.headers.get("Content-Type", "image/png")

    return f"data:{contentType};base64,{imageData}"