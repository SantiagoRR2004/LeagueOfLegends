import pandas as pd
import sqlite3
import json
import os


def deduplicateBattles(data: pd.DataFrame) -> pd.DataFrame:
    """
    An important factor seems to be that OP.GG sets the start time
    to 1-2 hours earlier.

    Counterexample that shouldn't be deduplicated:

    1775416680000,1663000,,,,,,
    1775424188128,2293244,EUW1_7811486278,CLASSIC,MATCHED_GAME,11,420,False
    1775426731755,2084447,EUW1_7811553711,CLASSIC,MATCHED_GAME,11,420,True
    1775429421754,1660922,EUW1_7811604100,CLASSIC,MATCHED_GAME,11,420,False

    Args:
        - data (pd.DataFrame): The DataFrame containing the battle data.

    Returns:
        - pd.DataFrame: The deduplicated battle data.
    """
    if "matchId" not in data:
        return data

    twoHours = 2 * 60 * 60 * 1000
    durationTolerance = 250 * 1000

    noMatchId = data["matchId"].isna()
    dropIndexes = []

    # Iterate inverse noMatchId
    for index in noMatchId[noMatchId].index:
        # Find a next battle with a matchId that is within the tolerance
        nextBattle = data.loc[
            (data.index > index)
            & (~noMatchId)
            & ((data["start"] - data.loc[index, "start"]).abs() <= twoHours)
            & ((data.loc[index, "time"] - data["time"]).abs() <= durationTolerance)
        ]

        if not nextBattle.empty:
            # Remove the battle with no matchId
            dropIndexes.append(index)

    return data.drop(index=dropIndexes).reset_index(drop=True)


def getLoLTimeData(userRow: pd.Series) -> pd.DataFrame:
    """
    Reads the LoL time data for the given username
    and checks that it has the expected format.

    Args:
        - userRow (pd.Series): A row from the profiles DataFrame containing the profile information.

    Returns:
        - pd.DataFrame: The LoL time data for the given username.
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    dataPath = os.path.join(os.path.dirname(currentDirectory), "data")

    dataFiles = []

    if not pd.isnull(userRow.puuid):
        dataFiles.append(os.path.join(dataPath, f"{userRow.puuid}.csv"))

    riotID = userRow.riotUsername + "#" + userRow.riotTag
    dataFiles.append(os.path.join(dataPath, f"{riotID}.csv"))

    if all(not os.path.exists(filePath) for filePath in dataFiles):
        # Return an empty DataFrame with the basic columns
        return pd.DataFrame(
            {
                "start": pd.Series(dtype="int64"),
                "time": pd.Series(dtype="int64"),
            }
        )

    dfs = []

    for filePath in dataFiles:
        if os.path.exists(filePath):
            dfs.append(pd.read_csv(filePath))

    df = pd.concat(dfs, ignore_index=True)

    # Check that it has the expected columns
    expectedColumns = {"start", "time"}
    if not expectedColumns.issubset(df.columns):
        raise ValueError(f"Expected columns {expectedColumns} not found in {filePath}")

    # Make the correct types
    df["start"] = df["start"].astype(int)
    df["time"] = df["time"].astype(int)

    # Use Int64 type for the columns to allow for NaN values
    for col in df.columns:
        if pd.api.types.is_float_dtype(df[col]):
            if df[col].dropna().apply(float.is_integer).all():
                df[col] = df[col].astype("Int64")

    # Only one file should exist
    riotIDFilePath = os.path.join(dataPath, f"{riotID}.csv")
    if not pd.isnull(userRow.puuid) and os.path.exists(riotIDFilePath):

        # Save the data to the puuid file
        puuidFilePath = os.path.join(dataPath, f"{userRow.puuid}.csv")
        df.to_csv(puuidFilePath, index=False)

        # Delete the old file
        os.remove(riotIDFilePath)

    return df


def saveProfiles(platform: str, profiles: dict) -> None:
    """
    Saves the {platform} profiles to the JSON file.

    It also sorts them in lowercase and saves them back to the file.

    Args:
        - profiles (dict): The {platform} profiles to save.

    Returns:
        - None
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    profilesPath = os.path.join(
        os.path.dirname(currentDirectory), f"profiles{platform}.json"
    )

    def naturalKey(s):
        return int(s) if s.isdigit() else s.lower()

    # Sort them in lowercase
    profiles = dict(sorted(profiles.items(), key=lambda item: naturalKey(item[0])))

    # Save correctly
    with open(profilesPath, "w", encoding="utf-8") as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)
        f.write("\n")


def getProfiles(platform: str) -> dict:
    """
    Reads the {platform} profiles from the JSON file.

    Args:
        - None

    Returns:
        - dict: The {platform} profiles.
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    profilesPath = os.path.join(
        os.path.dirname(currentDirectory), f"profiles{platform}.json"
    )

    with open(profilesPath, "r") as f:
        profiles = json.load(f)

    saveProfiles(platform, profiles)

    return profiles


def getLoLProfiles() -> dict:
    return getProfiles("LoL")


def getGitHubProfiles() -> dict:
    return getProfiles("GitHub")


def getProfileDatabase() -> pd.DataFrame:
    """
    Reads the profile database from the SQL file and returns it as a pandas DataFrame.

    If it has missing profiles, it adds them from the LoL and GitHub profiles.

    Args:
        - None

    Returns:
        - pd.DataFrame: The profile database.
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))

    sqlPath = os.path.join(os.path.dirname(currentDirectory), "league.sql")
    dbPath = os.path.join(os.path.dirname(currentDirectory), "league.db")

    # Delete previous database
    os.remove(dbPath) if os.path.exists(dbPath) else None

    # Generate new database
    conn = sqlite3.connect(dbPath)

    with open(sqlPath, "r", encoding="utf-8") as f:
        sqlScript = f.read()

    conn.executescript(sqlScript)

    profiles = pd.read_sql_query("SELECT * FROM profiles", conn)
    conn.close()

    # Add the new data to the existing DataFrame
    profilesLoL = getLoLProfiles()
    profilesGitHub = getGitHubProfiles()

    for riotID, githubID in profilesLoL.items():
        riotUsername, riotTag = riotID.split("#")
        githubUsername = profilesGitHub[str(githubID)]

        # Check whether a row with all these values exists
        mask = (
            (profiles["githubID"] == githubID)
            & (profiles["riotUsername"] == riotUsername)
            & (profiles["riotTag"] == riotTag)
            & (profiles["githubUsername"] == githubUsername)
        )

        if not mask.any():
            profiles.loc[len(profiles)] = {
                "githubID": githubID,
                "riotUsername": riotUsername,
                "riotTag": riotTag,
                "githubUsername": githubUsername,
            }

    return profiles


def saveProfileDatabase(profiles: pd.DataFrame) -> None:
    """
    Saves the profile database to the SQL file.

    Args:
        - profiles (pd.DataFrame): The profile database to save.

    Returns:
        - None
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    dbPath = os.path.join(os.path.dirname(currentDirectory), "league.db")
    sqlPath = os.path.join(os.path.dirname(currentDirectory), "league.sql")

    # Sort the columns by name
    profiles = profiles.reindex(sorted(profiles.columns, key=str.lower), axis=1)

    # Sort rows by puuid, then by riotUsername, githubUsername, and githubID
    # (avoid sorting duplicates when puuid is null)
    profiles.sort_values(
        by=["puuid", "riotUsername", "githubUsername", "githubID"],
        key=lambda col: (
            col.str.lower() if pd.api.types.is_string_dtype(col.dtype) else col
        ),
        inplace=True,
    )

    conn = sqlite3.connect(dbPath)
    profiles.to_sql(
        "profiles",
        conn,
        if_exists="replace",
        index=False,
        dtype={
            "githubID": "INTEGER",
            "lolProfileIconId": "INTEGER",
            "lolRevisionDate": "INTEGER",
            "lolLevel": "INTEGER",
        },
    )

    with open(sqlPath, "w", encoding="utf-8") as f:
        for line in conn.iterdump():
            f.write(line + "\n")

    conn.close()


def combineData(newData: pd.DataFrame, userRow: pd.Series) -> None:
    """
    Combines the new data with the existing data for the given user.

    Args:
        - newData (pd.DataFrame): The new data to combine.
        - userRow (pd.Series): A row from the profiles DataFrame containing the profile information.

    Returns:
        - None
    """
    currentDirectory = os.path.dirname(os.path.abspath(__file__))
    dataPath = os.path.join(os.path.dirname(currentDirectory), "data")

    if not pd.isnull(userRow.puuid):
        filePath = os.path.join(dataPath, f"{userRow.puuid}.csv")
    else:
        riotID = userRow.riotUsername + "#" + userRow.riotTag
        filePath = os.path.join(dataPath, f"{riotID}.csv")

    existingData = getLoLTimeData(userRow)
    combinedData = pd.concat([existingData, newData], ignore_index=True)

    combinedData = (
        combinedData.assign(none_count=combinedData.isna().sum(axis=1))
        .sort_values("none_count")
        .drop_duplicates(subset=["start"], keep="first")
        .drop(columns="none_count")
    )

    for col in combinedData.columns:
        if pd.api.types.is_float_dtype(combinedData[col]):
            if combinedData[col].dropna().apply(float.is_integer).all():
                combinedData[col] = combinedData[col].astype("Int64")

    combinedData.sort_values(by="start", inplace=True)
    combinedData = deduplicateBattles(combinedData)
    combinedData.to_csv(filePath, index=False)
