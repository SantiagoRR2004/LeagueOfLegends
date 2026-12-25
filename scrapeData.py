import tqdm
import src

if __name__ == "__main__":

    profiles = src.getProfileDatabase()

    newBattles = 0

    for row in tqdm.tqdm(
        profiles.itertuples(index=True),
        desc="Processing profiles",
        total=len(profiles),
    ):

        profiles = src.updateGeneralInformation(profiles, row.Index)

        newBattles += src.obtainBattles(profiles.loc[row.Index])

    assert newBattles > 0, "No new battles were found for any profile."
