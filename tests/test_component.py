"""Tests for Experimental Outcome Simulation Suite.

These tests verify the component works correctly before deployment.
"""

import pytest
import numpy as np
from life_vector_commons import TypedOutput, OutputPattern


class TestAnalyze:
    """Test the main analyze function."""

    def test_returns_required_keys(self):
        """Verify analyze returns outputs, metrics, and summary."""
        from modal_app import analyze

        result = analyze({})

        assert "outputs" in result, "Missing 'outputs' key"
        assert "metrics" in result, "Missing 'metrics' key"
        assert "summary" in result, "Missing 'summary' key"

    def test_outputs_are_valid_typed_outputs(self):
        """Verify all outputs conform to TypedOutput schema."""
        from modal_app import analyze

        result = analyze({})

        assert len(result["outputs"]) > 0, "Should have at least one output"

        for output in result["outputs"]:
            # Each output should have required fields
            assert "pattern" in output, "Output missing 'pattern'"
            assert "data" in output, "Output missing 'data'"
            assert "label" in output, "Output missing 'label'"
            assert "description" in output, "Output missing 'description'"

            # Pattern should be valid
            pattern = output["pattern"]
            valid_patterns = [p.value for p in OutputPattern]
            assert pattern in valid_patterns, f"Invalid pattern: {pattern}"

    def test_metrics_is_dict(self):
        """Verify metrics is a dictionary."""
        from modal_app import analyze

        result = analyze({})

        assert isinstance(result["metrics"], dict), "metrics should be a dict"
        assert len(result["metrics"]) > 0, "metrics should not be empty"

    def test_summary_is_string(self):
        """Verify summary is a string."""
        from modal_app import analyze

        result = analyze({})

        assert isinstance(result["summary"], str), "summary should be a string"
        assert len(result["summary"]) > 0, "summary should not be empty"
        assert "simulate" in result["summary"].lower(), "summary should mention simulation"

    def test_default_parameters(self):
        """Test simulation runs with default parameters."""
        from modal_app import analyze

        result = analyze({})

        # Should simulate default damage levels and repair efficacies
        metrics = result["metrics"]
        assert metrics["n_conditions"] == 20, "Should simulate 5 damage × 4 repair = 20 conditions"
        assert metrics["n_replicates"] == 100, "Default replicates should be 100"

    def test_custom_parameters(self):
        """Test simulation accepts custom parameters."""
        from modal_app import analyze

        custom_input = {
            'dna_damage_levels': [0.5, 1.0],
            'repair_efficacies': [0.3, 0.7],
            'replicates': 50
        }

        result = analyze(custom_input)

        metrics = result["metrics"]
        assert metrics["n_conditions"] == 4, "Should simulate 2 × 2 = 4 conditions"
        assert metrics["n_replicates"] == 50, "Should use custom replicates"


class TestSimulationLogic:
    """Test the scientific validity of simulation logic."""

    def test_high_damage_increases_senescence(self):
        """Higher damage should increase senescence probability."""
        from modal_app import analyze

        # Test low vs high damage
        low_damage = analyze({'dna_damage_levels': [0.1], 'repair_efficacies': [0.8], 'replicates': 50})
        high_damage = analyze({'dna_damage_levels': [5.0], 'repair_efficacies': [0.8], 'replicates': 50})

        # Find ranking outputs
        low_ranking = [o for o in low_damage["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]
        high_ranking = [o for o in high_damage["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]

        low_prob = low_ranking["data"]["scores"][0]
        high_prob = high_ranking["data"]["scores"][0]

        assert high_prob > low_prob, "High damage should have higher senescence probability"

    def test_low_repair_increases_senescence(self):
        """Lower repair efficacy should increase senescence probability."""
        from modal_app import analyze

        # Test high vs low repair efficiency
        low_repair = analyze({'dna_damage_levels': [1.0], 'repair_efficacies': [0.2], 'replicates': 50})
        high_repair = analyze({'dna_damage_levels': [1.0], 'repair_efficacies': [0.95], 'replicates': 50})

        # Find ranking outputs
        low_repair_ranking = [o for o in low_repair["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]
        high_repair_ranking = [o for o in high_repair["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]

        low_repair_prob = low_repair_ranking["data"]["scores"][0]
        high_repair_prob = high_repair_ranking["data"]["scores"][0]

        assert low_repair_prob > high_repair_prob, "Low repair should have higher senescence probability"

    def test_damage_accumulation_over_time(self):
        """Damage should accumulate over time."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        # Find time series output for damage
        damage_time_series = None
        for o in result["outputs"]:
            if o["pattern"] == OutputPattern.TIME_SERIES.value and "Damage" in o["label"]:
                damage_time_series = o
                break

        assert damage_time_series is not None, "Should have damage time series"
        values = damage_time_series["data"]["values"]

        # Damage should generally increase over time
        assert values[-1] > values[0], "Damage should accumulate over time"
        assert all(v >= 0 for v in values), "Damage should never be negative"

    def test_uncertainty_quantification(self):
        """Results should include uncertainty estimates."""
        from modal_app import analyze

        result = analyze({'replicates': 100})

        # Find ranking output with uncertainty
        ranking = [o for o in result["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]

        assert "score_std" in ranking["data"], "Should include standard deviation"
        assert len(ranking["data"]["score_std"]) > 0, "Should have uncertainty for all conditions"

        # Standard deviations should be reasonable (not zero, not huge)
        stds = ranking["data"]["score_std"]
        assert all(0 < s < 1 for s in stds), "Standard deviations should be in reasonable range"


class TestOutputPatterns:
    """Test that output patterns have correct data structures."""

    def test_key_metrics_pattern(self):
        """KEY_METRICS pattern should have metrics list."""
        from modal_app import analyze

        result = analyze({'replicates': 50})  # Faster test

        key_metrics_found = False
        for output in result["outputs"]:
            if output["pattern"] == OutputPattern.KEY_METRICS.value:
                key_metrics_found = True
                assert "metrics" in output["data"], "KEY_METRICS needs 'metrics' in data"
                metrics = output["data"]["metrics"]
                assert len(metrics) > 0, "Should have at least one metric"

                # Check metric structure
                for metric in metrics:
                    assert "name" in metric, "Metric needs name"
                    assert "value" in metric, "Metric needs value"

        assert key_metrics_found, "Should have at least one KEY_METRICS output"

    def test_time_series_pattern(self):
        """TIME_SERIES pattern should have correct data structure."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        time_series_found = False
        for output in result["outputs"]:
            if output["pattern"] == OutputPattern.TIME_SERIES.value:
                time_series_found = True
                assert "timestamps" in output["data"], "TIME_SERIES needs 'timestamps' in data"
                assert "values" in output["data"], "TIME_SERIES needs 'values' in data"
                assert len(output["data"]["timestamps"]) == len(output["data"]["values"]), "Timestamps and values should match"

        assert time_series_found, "Should have at least one TIME_SERIES output"

    def test_ranking_pattern(self):
        """RANKING pattern should have correct structure."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        ranking_found = False
        for output in result["outputs"]:
            if output["pattern"] == OutputPattern.RANKING.value:
                ranking_found = True
                data = output["data"]
                assert "items" in data, "RANKING needs items"
                assert "scores" in data, "RANKING needs scores"
                assert len(data["items"]) == len(data["scores"]), "Items and scores should match"

        assert ranking_found, "Should have at least one RANKING output"

    def test_matrix_pattern(self):
        """MATRIX pattern should have correct structure."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        matrix_found = False
        for output in result["outputs"]:
            if output["pattern"] == OutputPattern.MATRIX.value:
                matrix_found = True
                data = output["data"]
                assert "values" in data, "MATRIX needs values"
                assert "rows" in data, "MATRIX needs rows"
                assert "cols" in data, "MATRIX needs cols"

                # Check values is 2D list
                assert isinstance(data["values"], list), "values should be a list"
                assert len(data["values"]) > 0, "values should not be empty"
                assert isinstance(data["values"][0], list), "values should be 2D list"

                # Check dimensions match
                assert len(data["values"]) == len(data["rows"]), "Matrix rows should match row labels"
                assert len(data["values"][0]) == len(data["cols"]), "Matrix cols should match col labels"

        assert matrix_found, "Should have at least one MATRIX output"

    def test_tabular_pattern(self):
        """TABULAR pattern should have correct structure."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        tabular_found = False
        for output in result["outputs"]:
            if output["pattern"] == OutputPattern.TABULAR.value:
                tabular_found = True
                data = output["data"]
                assert "columns" in data, "TABULAR needs columns"
                assert "rows" in data, "TABULAR needs rows"

                # Check all rows have same length as columns
                n_cols = len(data["columns"])
                for row in data["rows"]:
                    assert len(row) == n_cols, "All rows should have same number of columns"

        assert tabular_found, "Should have at least one TABULAR output"


class TestIntegration:
    """Integration tests."""

    def test_reproducibility(self):
        """Test that simulation is reproducible with same seed."""
        from modal_app import analyze

        # Run twice with same parameters
        result1 = analyze({'replicates': 50})
        result2 = analyze({'replicates': 50})

        # Extract ranking scores
        ranking1 = [o for o in result1["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]
        ranking2 = [o for o in result2["outputs"] if o["pattern"] == OutputPattern.RANKING.value][0]

        scores1 = ranking1["data"]["scores"]
        scores2 = ranking2["data"]["scores"]

        # Should be identical due to fixed random seed
        assert len(scores1) == len(scores2), "Should have same number of conditions"
        for s1, s2 in zip(scores1, scores2):
            assert abs(s1 - s2) < 1e-10, "Results should be identical with same seed"


class TestAcceptanceCriteria:
    """Test acceptance criteria from problem specification."""

    def test_output_valid(self):
        """Verify output is valid and contains expected elements."""
        from modal_app import analyze

        result = analyze({'replicates': 50})

        # Must have outputs
        assert len(result["outputs"]) >= 5, "Should have multiple output types"

        # Must have metrics
        assert "n_conditions" in result["metrics"], "Should report number of conditions"
        assert "n_replicates" in result["metrics"], "Should report number of replicates"

        # Must have meaningful summary
        assert len(result["summary"]) > 100, "Summary should be comprehensive"
        assert "condition" in result["summary"].lower(), "Summary should mention conditions"

        # Should enable strategic planning (test by verifying ranking exists)
        ranking_exists = any(
            o["pattern"] == OutputPattern.RANKING.value
            for o in result["outputs"]
        )
        assert ranking_exists, "Should provide ranking for strategic planning"


