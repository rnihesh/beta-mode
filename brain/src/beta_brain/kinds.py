from beta_contracts import CueKind as C
from beta_contracts import RedFlag, RiskLevel, ScamKind

DANGER_AT = 60
WATCH_AT = 30


def level_for(risk: int) -> RiskLevel:
    if risk >= DANGER_AT:
        return RiskLevel.DANGER
    return RiskLevel.WATCH if risk >= WATCH_AT else RiskLevel.SAFE


def kind_for(flags: list[RedFlag]) -> ScamKind | None:
    """Name the script from its cues, most specific first."""
    cues = {f.cue for f in flags}
    if not cues - {C.URGENCY}:
        return None
    order: list[tuple[bool, ScamKind]] = [
        (C.FAMILY_EMERGENCY in cues, ScamKind.FAMILY_EMERGENCY),
        (C.UTILITY_CUT in cues, ScamKind.UTILITY_CUT),
        (C.PARCEL in cues, ScamKind.PARCEL),
        (C.ARREST_THREAT in cues, ScamKind.DIGITAL_ARREST),
        ({C.AUTHORITY, C.ISOLATION} <= cues, ScamKind.DIGITAL_ARREST),
        (C.SIM_BLOCK in cues, ScamKind.SIM_BLOCK),
        ({C.AUTHORITY, C.ACCUSATION} <= cues, ScamKind.DIGITAL_ARREST),
        (C.ACCOUNT_BLOCK in cues, ScamKind.KYC_BLOCK),
        (C.REMOTE_ACCESS in cues, ScamKind.REMOTE_ACCESS),
        (C.PRIZE_OR_JOB in cues, ScamKind.PRIZE_OR_JOB),
        (C.CREDENTIALS in cues, ScamKind.CREDENTIALS),
    ]
    return next((kind for hit, kind in order if hit), ScamKind.OTHER)
