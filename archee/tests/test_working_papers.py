from backend.arche import PaperLocation


def test_paper_location_enum():
    assert PaperLocation.STACK.value == 'stack'
