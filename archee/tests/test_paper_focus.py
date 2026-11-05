from backend.arche.paper_focus import PaperFocus


def test_focus_defaults():
    focus=PaperFocus()
    assert focus.focused_paper_id is None
