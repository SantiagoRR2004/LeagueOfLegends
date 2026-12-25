from src.riotAPI import API_KEY
import pandas as pd
import src


def obtainBattles(userRow: pd.Series) -> int:
    """
    Obtains the battles for the given user row. If the Riot API key is available and
    the user's puuid is present, it will use the Riot API to obtain the battles.

    Otherwise, it will scrape the battles from OP.GG.

    Args:
        - userRow (pd.Series): A row from the profiles DataFrame containing the profile information.

    Returns:
        - int: The number of new battles found for the given profile.
    """
    if API_KEY is not None and not pd.isnull(userRow.puuid):
        # TODO: Use the Riot API
        return 0
    else:
        return src.scrapeBattles(userRow)
