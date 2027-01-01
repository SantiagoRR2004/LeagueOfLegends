import os
import subprocess


def reportMissingProfile(riotID: str, githubUsername: str) -> None:
    """
    Create and assign a GitHub issue when a League profile cannot be found.

    Args:
        - riotID (str): The Riot ID whose League profile could not be found.
        - githubUsername (str): The GitHub username of the player, used for assigning the issue.

    Returns:
        - None
    """
    token = os.getenv("GITHUB_TOKEN")
    repository = os.getenv("GITHUB_REPOSITORY")

    if not token or not repository:
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required to create an issue.")
        return

    issueTitle = f"Missing League profile: {riotID}"
    issueBody = (
        f"@{githubUsername}, the scraper could not find the League of Legends profile "
        f"`{riotID}` on OP.GG. Please verify the username and tag."
    )
    environment = {**os.environ, "GH_TOKEN": token}

    try:
        createdIssue = subprocess.run(
            [
                "gh",
                "issue",
                "create",
                "--repo",
                repository,
                "--title",
                issueTitle,
                "--body",
                issueBody,
                "--assignee",
                githubUsername,
            ],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
        )
        print(f"Created issue for {riotID}: {createdIssue.stdout.strip()}")
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Could not create a GitHub issue for {riotID}: {error}")
