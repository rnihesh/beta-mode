"""Brain: transcript or message in, verdict with evidence out."""

from .advisories import advisory_for, all_advisories
from .agent import Judge, make_judge
from .assess import CallAssessor, check_message
from .drills import DrillSession, get_script, list_scripts
from .screenshot import FORMATS, ScreenReader, make_screen_reader
from .system_one import CueReader, make_reader
from .voices import FOLDER as voice_folder
from .warnings import warning_for

__all__ = [
    "FORMATS",
    "CallAssessor",
    "CueReader",
    "DrillSession",
    "Judge",
    "ScreenReader",
    "advisory_for",
    "all_advisories",
    "check_message",
    "get_script",
    "list_scripts",
    "make_judge",
    "make_reader",
    "make_screen_reader",
    "voice_folder",
    "warning_for",
]
