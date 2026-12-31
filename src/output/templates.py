"""
Templates for the posts that are published by this bot. These contain placeholder values which
will be replaced by actual values prior to posting.
"""

TOUCHDOWN_HEADER_TEMPLATE = """\
{team} touchdown!

"""

PASSING_TEMPLATE = """\
{passer} throws {article} {yards}-yard TD pass to {player} {time}."""

RUSHING_TEMPLATE = """\
{player} runs it in from {yards} {yard_word} out {time}."""

OTHER_TEMPLATE = """\
{player} scores on {article} {yards}-yard {play} {time}."""

END_ZONE_TEMPLATE = """\
{player} scores on a {play} in the end zone {time}."""

UNKNOWN_TEMPLATE = """\
{description} {time}."""

SCORE_TEMPLATE = """\
{away_team}: {away_score} | {home_team}: {home_score}"""

FOOTER_TEMPLATE = """

{away_team}: {away_score} | {home_team}: {home_score}

{hashtags}
"""
