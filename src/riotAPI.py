from dotenv import load_dotenv
import pandas as pd
import urllib.parse
import requests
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
    response = requests.get(
        url,
        headers={
            "Accept": "application/json",
            "X-Riot-Token": API_KEY,
        },
    )

    response.raise_for_status()
    time.sleep(0.1)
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
            f"{urllib.parse.quote(row.lolUsername)}/{urllib.parse.quote(row.lolTag)}",
        )

        row.puuid = account["puuid"]
        assert row.lolUsername == account["gameName"]
        assert row.lolTag == account["tagLine"]

        assert set(account.keys()) == set(
            ["puuid", "gameName", "tagLine"]
        ), f"Unexpected keys in account response: {account.keys()}"

    # Account by puuid
    account = riotRequest(
        f"{REGIONAL_HOST}/riot/account/v1/accounts/by-puuid/{row.puuid}",
    )

    assert row.puuid == account["puuid"]
    # TODO: The user can change their name/tag, but never the puuid
    assert row.lolUsername == account["gameName"]
    assert row.lolTag == account["tagLine"]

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
