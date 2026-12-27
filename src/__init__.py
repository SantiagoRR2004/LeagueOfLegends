from .files import (
    getWorkWeeks,
    getLoLTimeData,
    getProfileDatabase,
    saveProfileDatabase,
    combineData,
    getProfiles,
    saveProfiles,
)
from .markdownFunctions import markdownTable, loadMarkdownParts
from .OP_GG import scrapeBattles
from .riotAPI import updateGeneralInformation, obtainBattlesRiot
from .orchestrator import obtainBattles
