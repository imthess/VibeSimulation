"""The Verilog of a Logisim project, written from the circuits (shared by the live pane, the download and 'open in the Verilog workspace')."""


def project_verilog(doc):
    """-> (text, None) or (None, why). `doc` is the Logisim Document; it is left exactly as it was (its circuits are published again afterwards,
    because the temporary Verilog document points the subcircuit lookup at its own copy)."""
    from vibesimulation.workspaces.verilog.project.document import VlsiDocument
    if not doc.valid: return None, "The circuit has a problem: " + (doc.errors[0] if doc.errors else "fix it first.")
    try:
        tmp = VlsiDocument(); tmp.load_project(doc.project_text()); text = tmp.verilog_project()
    except Exception as e: return None, str(e)
    finally:
        try: doc._publish()
        except Exception: pass
    if not text.strip(): return None, "There is no circuit yet."
    return text, None
