from backend.arche import create_artifact_record, create_working_paper
from backend.arche.paper_focus import PaperFocus
from backend.arche.paper_stack import PaperStack
from backend.arche.working_session import WorkingSession, create_working_session


def make_paper(title: str = "Paper"):
    return create_working_paper(create_artifact_record(title, "notes"))


def paper_id(paper):
    return paper.artifact.manifest.artifact_id


def test_session_defaults():
    session = WorkingSession()

    assert isinstance(session.stack, PaperStack)
    assert isinstance(session.focus, PaperFocus)
    assert session.metadata == {}


def test_create_working_session_uses_supplied_surfaces():
    stack = PaperStack(metadata={"stack": "kept"})
    focus = PaperFocus(focused_paper_id="paper-1")

    session = create_working_session(
        stack=stack,
        focus=focus,
        metadata={"session": "active"},
    )

    assert session.stack is stack
    assert session.focus is focus
    assert session.metadata == {"session": "active"}


def test_session_as_dict_serializes_surfaces():
    session = create_working_session(metadata={"kind": "working"})

    snapshot = session.as_dict()

    assert snapshot["stack"]["papers"] == []
    assert snapshot["focus"]["focused_paper_id"] is None
    assert snapshot["metadata"] == {"kind": "working"}


def test_add_paper_routes_through_stack():
    session = WorkingSession()
    paper = make_paper("Draft")

    added = session.add_paper(paper)

    assert added is paper
    assert session.stack.get(paper_id(paper)) is paper


def test_focus_paper_routes_through_focus():
    session = WorkingSession()
    paper = session.add_paper(make_paper("Focused"))

    focused = session.focus_paper(paper_id(paper))

    assert focused is paper
    assert session.focus.focused_paper_id == paper_id(paper)
    assert session.focus.is_focused(paper_id(paper)) is True


def test_focus_paper_returns_none_for_missing_paper():
    session = WorkingSession()

    focused = session.focus_paper("missing")

    assert focused is None
    assert session.focus.focused_paper_id is None


def test_clear_focus_preserves_stack():
    session = WorkingSession()
    paper = session.add_paper(make_paper("Focused"))
    session.focus_paper(paper_id(paper))

    session.clear_focus()

    assert session.focus.focused_paper_id is None
    assert session.stack.get(paper_id(paper)) is paper


def test_active_paper_prefers_focus_over_stack_candidate():
    focused = make_paper("Focused")
    pinned = make_paper("Pinned")
    session = create_working_session()
    session.add_paper(focused)
    session.add_paper(pinned)
    session.stack.pin(paper_id(pinned))
    session.focus_paper(paper_id(focused))

    assert session.active_paper() is focused


def test_active_paper_falls_back_to_stack_candidate():
    paper = make_paper("Pinned")
    session = create_working_session()
    session.add_paper(paper)
    session.stack.pin(paper_id(paper))

    assert session.active_paper() is paper
