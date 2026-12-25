from .files import (
    getWorkWeeks,
    getLoLTimeData,
    getProfileDatabase,
    saveProfileDatabase,
    combineData,
)
from .markdownFunctions import markdownTable, loadMarkdownParts
from .scraping import getBattlesFromHTML, getHTML
from .riotAPI import updateGeneralInformation
