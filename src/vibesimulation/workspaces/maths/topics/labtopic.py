"""The Lab (MATLAB-style workspace) listed as one more topic of the Mathematics tab; choosing it opens the Lab in the same tab."""
from vibesimulation.workspaces.maths.topics.base import Topic

TOPICS = [Topic("lab", "Workspace", "Lab · MATLAB-style", "Matrices, scripts, plots, ODEs and a debugger: a MATLAB-style environment inside the Mathematics tab.", [], None, view="lab")]
