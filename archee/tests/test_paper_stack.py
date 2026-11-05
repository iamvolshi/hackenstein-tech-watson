from backend.arche import PaperLocation, create_artifact_record, create_working_paper
from backend.arche.paper_stack import PaperStack, create_paper_stack


def make_paper(title: str = "Paper"):
    return create_working_paper(create_artifact_record(title, "notes"))


def paper_id(paper):
    return paper.artifact.manifest.artifact_id


def test_stack_starts_empty():
    stack = PaperStack()

    assert stack.papers == []


def test_create_paper_stack_copies_initial_papers_and_metadata():
    paper = make_paper()

    stack = create_paper_stack([paper], metadata={"kind": "workspace"})

    assert stack.papers == [paper]
    assert stack.metadata == {"kind": "workspace"}


def test_add_and_get_paper():
    stack = PaperStack()
    paper = make_paper("Draft")

    added = stack.add(paper)

    assert added is paper
    assert stack.get(paper_id(paper)) is paper


def test_remove_paper_from_collection():
    stack = create_paper_stack([make_paper("A"), make_paper("B")])
    target = stack.papers[0]

    removed = stack.remove(paper_id(target))

    assert removed is target
    assert target not in stack.papers
    assert len(stack.papers) == 1


def test_archive_moves_paper_and_clears_active_flags():
    paper = make_paper()
    paper.opened = True
    paper.foreground = True
    paper.pinned = True
    stack = create_paper_stack([paper])

    archived = stack.archive(paper_id(paper))

    assert archived is paper
    assert paper.location == PaperLocation.ARCHIVE
    assert paper.opened is False
    assert paper.foreground is False
    assert paper.pinned is False


def test_trash_moves_paper_and_clears_active_flags():
    paper = make_paper()
    paper.opened = True
    paper.foreground = True
    paper.pinned = True
    stack = create_paper_stack([paper])

    trashed = stack.trash(paper_id(paper))

    assert trashed is paper
    assert paper.location == PaperLocation.TRASH
    assert paper.opened is False
    assert paper.foreground is False
    assert paper.pinned is False


def test_pin_makes_one_active_candidate():
    first = make_paper("First")
    second = make_paper("Second")
    stack = create_paper_stack([first, second])

    pinned = stack.pin(paper_id(second))

    assert pinned is second
    assert second.pinned is True
    assert second.foreground is True
    assert first.pinned is False
    assert stack.active_paper() is second


def test_unpin_specific_paper():
    paper = make_paper()
    stack = create_paper_stack([paper])
    stack.pin(paper_id(paper))

    unpinned = stack.unpin(paper_id(paper))

    assert unpinned is paper
    assert paper.pinned is False


def test_active_paper_prefers_pinned_then_foreground_then_opened():
    opened = make_paper("Opened")
    foreground = make_paper("Foreground")
    pinned = make_paper("Pinned")
    opened.opened = True
    foreground.foreground = True
    pinned.pinned = True
    stack = create_paper_stack([opened, foreground, pinned])

    assert stack.active_paper() is pinned

    pinned.pinned = False
    assert stack.active_paper() is foreground

    foreground.foreground = False
    assert stack.active_paper() is opened
