from backend.arche import ContextBudget, create_context_budget


def test_context_budget_defaults_are_not_capacity_constrained():
    budget = ContextBudget()

    assert budget.capacity_constrained is False
    assert budget.input_capacity_constrained is False
    assert budget.output_capacity_constrained is False


def test_context_budget_detects_input_capacity_constraint():
    budget = create_context_budget(
        input_tokens_needed=9000,
        context_window_required=8000,
    )

    assert budget.input_capacity_constrained is True
    assert budget.capacity_constrained is True


def test_context_budget_detects_output_capacity_constraint():
    budget = create_context_budget(
        output_tokens_needed=2000,
        output_tokens_cap=1000,
    )

    assert budget.output_capacity_constrained is True
    assert budget.capacity_constrained is True


def test_context_budget_separates_capacity_from_resource_posture():
    budget = create_context_budget(
        input_tokens_needed=9000,
        context_window_required=8000,
        paid_context_allowed=False,
    )

    assert budget.capacity_constrained is True
    assert budget.paid_context_allowed is False
