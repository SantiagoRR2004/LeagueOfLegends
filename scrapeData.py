import tqdm
import src

if __name__ == "__main__":

    profiles = src.getProfileDatabase()

    foundNewBattles = False

    for row in tqdm.tqdm(
        profiles.itertuples(index=True),
        desc="Processing profiles",
        total=len(profiles),
    ):

        src.updateGeneralInformation(profiles, row.Index)

        username = row.lolUsername + "#" + row.lolTag

        soup = src.getHTML(username, row.githubUsername)
        df = src.getBattlesFromHTML(soup)

        if not df.empty:
            foundNewBattles = True

        src.combineData(df, username)

    assert foundNewBattles, "No new battles were found for any profile."
