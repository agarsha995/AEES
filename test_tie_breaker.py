from adaptive_scheduler import AdaptiveScheduler


class DummyNode:

    def __init__(self, node_id):
        self.node_id = node_id


scheduler = AdaptiveScheduler()

node1 = DummyNode("CPU1")
node2 = DummyNode("CPU2")


def run_test(test_name, evaluated_nodes, expected_node):
    """
    Run one tie-breaking test and verify the selected node.
    """

    print()
    print("=" * 60)
    print(test_name)
    print("=" * 60)

    selected = scheduler.select_best_node(evaluated_nodes)

    selected_node = selected["node"].node_id

    print("Expected Node :", expected_node)
    print("Selected Node :", selected_node)

    if selected_node == expected_node:

        print("RESULT        : PASS")

    else:

        print("RESULT        : FAIL")

        raise AssertionError(
            f"Expected {expected_node}, "
            f"but selected {selected_node}"
        )


# ============================================================
# Test 1 — EAS resolves the tie
# ============================================================

run_test(
    "TEST 1 — EAS Tie-Breaking",

    [
        {
            "node": node1,
            "aees_score": 0.750000,
            "eas_score": 0.70,
            "load_balance_score": 0.80,
            "utilization_score": 0.60
        },

        {
            "node": node2,
            "aees_score": 0.750000,
            "eas_score": 0.85,
            "load_balance_score": 0.60,
            "utilization_score": 0.40
        }
    ],

    "CPU2"
)


# ============================================================
# Test 2 — ALBS resolves the tie
# ============================================================

run_test(
    "TEST 2 — ALBS Tie-Breaking",

    [
        {
            "node": node1,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.70,
            "utilization_score": 0.60
        },

        {
            "node": node2,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.90,
            "utilization_score": 0.40
        }
    ],

    "CPU2"
)


# ============================================================
# Test 3 — Utilization Score resolves the tie
# ============================================================

run_test(
    "TEST 3 — Utilization Score Tie-Breaking",

    [
        {
            "node": node1,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.80,
            "utilization_score": 0.40
        },

        {
            "node": node2,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.80,
            "utilization_score": 0.70
        }
    ],

    "CPU2"
)


# ============================================================
# Test 4 — Node ID resolves a complete tie
# ============================================================

run_test(
    "TEST 4 — Deterministic Node-ID Fallback",

    [
        {
            "node": node1,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.80,
            "utilization_score": 0.70
        },

        {
            "node": node2,
            "aees_score": 0.750000,
            "eas_score": 0.80,
            "load_balance_score": 0.80,
            "utilization_score": 0.70
        }
    ],

    "CPU1"
)


# ============================================================
# Final result
# ============================================================

print()
print("=" * 60)
print("ALL TIE-BREAKING TESTS PASSED")
print("=" * 60)
