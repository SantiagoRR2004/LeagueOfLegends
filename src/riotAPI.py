from dotenv import load_dotenv
import pandas as pd
import urllib.parse
import requests
import json
import time
import src
import os

currentDirectory = os.path.dirname(os.path.abspath(__file__))
envPath = os.path.join(os.path.dirname(currentDirectory), ".env")

if os.path.exists(envPath):
    load_dotenv(envPath)

API_KEY = os.getenv("RIOT_API_KEY")
REGIONAL_HOST = "https://europe.api.riotgames.com"
PLATFORM_HOST = "https://euw1.api.riotgames.com"


def riotRequest(url: str) -> dict:
    """
    Make a request to the Riot API and return the JSON response.

    Args:
        - url (str): The URL to make the request to.

    Returns:
        - dict: The JSON response from the Riot API.
    """
    headers = {
        "Accept": "application/json",
        "X-Riot-Token": API_KEY,
    }
    waitTime = 0
    goodResponse = False

    while not goodResponse:

        time.sleep(waitTime + 0.1)
        response = requests.get(url, headers=headers)

        try:
            response.raise_for_status()
            goodResponse = True
        except requests.exceptions.HTTPError as e:
            waitTime = int(response.headers["Retry-After"])

    return response.json()


def updateGeneralInformation(profilesDB: pd.DataFrame, rowID: int) -> pd.DataFrame:
    """
    Update the general information for a specific row in the profiles database.

    Args:
        - profilesDB (pd.DataFrame): The profiles database.
        - rowID (int): The ID of the row to update.

    Returns:
        - pd.DataFrame: The updated profiles database.
    """
    if API_KEY is None:
        return profilesDB

    row = profilesDB.loc[rowID].copy()

    # Find the puuid if it's not already present
    if pd.isnull(row.puuid):
        account = riotRequest(
            f"{REGIONAL_HOST}/riot/account/v1/accounts/by-riot-id/"
            f"{urllib.parse.quote(row.riotUsername)}/{urllib.parse.quote(row.riotTag)}",
        )

        row.puuid = account["puuid"]
        assert row.riotUsername == account["gameName"]
        assert row.riotTag == account["tagLine"]

        assert set(account.keys()) == set(
            ["puuid", "gameName", "tagLine"]
        ), f"Unexpected keys in account response: {account.keys()}"

    # Account by puuid
    account = riotRequest(
        f"{REGIONAL_HOST}/riot/account/v1/accounts/by-puuid/{row.puuid}",
    )

    assert row.puuid == account["puuid"]

    if row.riotUsername != account["gameName"] or row.riotTag != account["tagLine"]:
        oldRiotID = row.riotUsername + "#" + row.riotTag

        row.riotUsername = account["gameName"]
        row.riotTag = account["tagLine"]

        newRiotID = row.riotUsername + "#" + row.riotTag

        # Update profilesLoL.json
        lolProfiles = src.getProfiles("LoL")

        githubID = lolProfiles[oldRiotID]
        del lolProfiles[oldRiotID]
        lolProfiles[newRiotID] = githubID

        src.saveProfiles("LoL", lolProfiles)

    assert set(account.keys()) == set(
        ["puuid", "gameName", "tagLine"]
    ), f"Unexpected keys in account response: {account.keys()}"

    # Generic lol information
    summoner = riotRequest(
        f"{PLATFORM_HOST}/lol/summoner/v4/summoners/by-puuid/{row.puuid}",
    )

    row["lolProfileIconId"] = int(summoner["profileIconId"])
    row["lolRevisionDate"] = int(summoner["revisionDate"])
    row["lolLevel"] = int(summoner["summonerLevel"])
    assert row.puuid == summoner["puuid"]

    assert set(summoner.keys()) == set(
        ["profileIconId", "revisionDate", "summonerLevel", "puuid"]
    ), f"Unexpected keys in summoner response: {summoner.keys()}"

    # Region
    for game in ["lol", "tft"]:
        region = riotRequest(
            f"{REGIONAL_HOST}/riot/account/v1/region/by-game/{game}/by-puuid/{row.puuid}",
        )

        row[f"{game}Region"] = region["region"]

        assert row.puuid == region["puuid"]
        assert region["game"] == game

        assert set(region.keys()) == set(
            ["region", "game", "puuid"]
        ), f"Unexpected keys in region response: {region.keys()}"

    # Check if there are any changes to the row
    if not profilesDB.loc[rowID].equals(row):

        profilesDB.loc[rowID] = row
        src.saveProfileDatabase(profilesDB)

    return profilesDB


def obtainBattleInfo(matchId: str, userPuuid: str) -> dict:
    """
    Obtain the battle information for a specific match ID.

    https://developer.riotgames.com/apis#match-v5/GET_getMatch

    Args:
        - matchId (str): The match ID to obtain information for.
        - userPuuid (str): The PUUID of the user to obtain information for.

    Returns:
        - dict: The battle information for the specified match ID.
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    matchFolder = os.path.join(os.path.dirname(currentDirectory), "matches")
    matchFile = os.path.join(matchFolder, f"{matchId}.json")
    os.makedirs(matchFolder, exist_ok=True)

    if os.path.exists(matchFile):
        with open(matchFile, "r", encoding="utf-8") as f:
            match = json.load(f)

    else:
        match = riotRequest(f"{REGIONAL_HOST}/lol/match/v5/matches/{matchId}")

    matchInfo = match["info"]
    if matchInfo["endOfGameResult"] != "GameComplete":
        return {}

    # Store all the match information
    if not os.path.exists(matchFile):
        with open(matchFile, "w", encoding="utf-8") as f:
            json.dump(match, f, indent=2, ensure_ascii=False)
            f.write("\n")

    assert matchId == match["metadata"]["matchId"]
    assert matchId.endswith(str(matchInfo["gameId"]))
    assert matchId.endswith(matchInfo["gameName"].split("-")[-1])
    assert matchInfo["gameEndTimestamp"] > matchInfo["gameCreation"]

    toret = {
        "matchId": matchId,
        "start": matchInfo["gameCreation"],
        "time": matchInfo["gameEndTimestamp"] - matchInfo["gameCreation"],
        "gameMode": matchInfo["gameMode"],
        "gameType": matchInfo["gameType"],
        "mapId": matchInfo["mapId"],
        "queueId": matchInfo["queueId"],
    }

    participants = matchInfo["participants"]

    for p in participants:
        if p["puuid"] == userPuuid:
            toret["win"] = p["win"]

    return toret


def obtainBattlesRiot(userRow: pd.Series) -> int:
    """
    Obtains the battles for the given user row.

    Args:
        - userRow (pd.Series): A row from the profiles DataFrame containing the profile information.

    Returns:
        - int: The number of new battles found for the given profile.
    """
    if API_KEY is None:
        return 0

    matchIds = []
    obtained = 100

    while obtained == 100:

        ids = riotRequest(
            f"{REGIONAL_HOST}/lol/match/v5/matches/by-puuid/{userRow.puuid}/ids"
            f"?start={len(matchIds)}&count={100}",
        )
        matchIds.extend(ids)
        obtained = len(ids)

    previousBattles = src.getLoLTimeData(userRow)

    # If the column matchId doesn't exist
    if "matchId" not in previousBattles.columns:
        search = matchIds
    else:
        previousBattleIds = set(previousBattles["matchId"])
        search = [matchId for matchId in matchIds if matchId not in previousBattleIds]

    battles = []

    for matchId in search:
        battleInfo = obtainBattleInfo(matchId, userRow.puuid)
        if battleInfo:
            battles.append(battleInfo)

    # Store the new battles
    src.combineData(pd.DataFrame(battles), userRow)

    return len(matchIds)
