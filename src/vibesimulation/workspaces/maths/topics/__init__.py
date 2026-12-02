"""Every maths topic, grouped for the list on the left of the Mathematics page."""
from vibesimulation.workspaces.maths.topics import calculator, complexnum, functions, geometry, labtopic, limits, mlmath, series, stats, surfaces

TOPICS = calculator.TOPICS + functions.TOPICS + limits.TOPICS + geometry.TOPICS + complexnum.TOPICS + surfaces.TOPICS + stats.TOPICS + series.TOPICS + mlmath.TOPICS + labtopic.TOPICS
BY_KEY = {t.key: t for t in TOPICS}
GROUPS = []
for _t in TOPICS:
    if _t.group not in GROUPS: GROUPS.append(_t.group)
