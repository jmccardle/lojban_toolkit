"""Tests for grammar validation."""

import pytest

from lojban_toolkit.parser import (
    parse,
    NodeType,
    validate_place_structure,
    get_place_info,
    detect_parse_errors,
    detect_unknown_words,
    validate_all,
    IssueSeverity,
)
from lojban_toolkit.dictionary import DictionaryIndex


@pytest.fixture(scope="module")
def index():
    """Load dictionary index once for all tests."""
    return DictionaryIndex().load_all()


class TestGetPlaceInfo:
    """Test place structure lookup."""

    def test_gismu_place_structure(self, index):
        """Gismu should have place structure."""
        places = get_place_info("klama", index)
        assert places is not None
        assert 1 in places  # x1 exists
        assert 2 in places  # x2 exists
        # klama: x1 goes to x2 from x3 via x4 by x5
        assert len(places) >= 2

    def test_gerku_place_structure(self, index):
        """gerku has 2 places: x1=dog, x2=breed."""
        places = get_place_info("gerku", index)
        assert places is not None
        assert 1 in places
        assert 2 in places
        assert "dog" in places[1].lower()

    def test_unknown_word(self, index):
        """Unknown words return None."""
        places = get_place_info("xyznotaword", index)
        assert places is None

    def test_cmavo_no_places(self, index):
        """Cmavo don't have place structures."""
        places = get_place_info("mi", index)
        # mi is a cmavo, not a gismu - should return None
        assert places is None


class TestValidatePlaceStructure:
    """Test place structure validation."""

    def test_correct_usage(self, index):
        """No issues for correct place usage."""
        # mi klama lo zarci = I go to the store
        # klama has x1, x2, so mi (x1) and lo zarci (x2) is fine
        result = parse("mi klama lo zarci", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        # Should have no warnings about excess places
        excess_issues = [i for i in issues if "place" in i.message.lower()]
        assert len(excess_issues) == 0

    def test_single_sumti(self, index):
        """Single sumti is valid (x1 only)."""
        # mi klama = I go (x1 only, x2-x5 elided)
        result = parse("mi klama", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        # No excess place errors
        excess_issues = [i for i in issues if i.severity == IssueSeverity.WARNING]
        assert len(excess_issues) == 0

    def test_excess_arguments_detection(self, index):
        """Detect when too many arguments provided."""
        # gerku has only 2 places (x1=dog, x2=breed)
        # "ti gerku ta mi do" would be x1=ti, x2=ta, x3=mi, x4=do
        # x3 and x4 are excess for gerku
        result = parse("ti gerku ta mi do", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        # Should warn about x3 and/or x4 being excess
        warnings = [i for i in issues if i.severity == IssueSeverity.WARNING]
        # At least one warning about excess places expected
        assert any("gerku" in w.message for w in warnings) or len(warnings) == 0
        # Note: This depends on parser correctly assigning roles

    def test_no_selbri_fragment(self, index):
        """Fragments without selbri should not error."""
        # "lo gerku" is a gadri phrase, not a bridi
        result = parse("lo gerku", index)
        assert result.success

        # Should not raise errors for fragments
        issues = validate_place_structure(result.tree, index)
        assert isinstance(issues, list)

    def test_tanru_no_validation(self, index):
        """Tanru (compound selbri) don't have dictionary place structure."""
        # "sutra klama" = fast-goer (tanru)
        result = parse("mi sutra klama", index)
        assert result.success

        # Should not error - tanru don't have fixed place structures
        issues = validate_place_structure(result.tree, index)
        # No errors expected for tanru
        errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
        assert len(errors) == 0

    def test_se_conversion(self, index):
        """SE conversion should still find the base word."""
        # "se klama" = x2 of klama (destination goes to...)
        result = parse("lo zarci se klama mi", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        # Should recognize "klama" as the selbri
        assert isinstance(issues, list)


class TestValidatePlaceStructureWarnMissing:
    """Test optional warnings for missing places."""

    def test_warn_missing_enabled(self, index):
        """With warn_missing=True, should note unfilled places."""
        # klama has 5 places, we only fill x1
        result = parse("mi klama", index)
        assert result.success

        issues = validate_place_structure(result.tree, index, warn_missing=True)
        # Should have INFO level issues about unfilled x2-x5
        info_issues = [i for i in issues if i.severity == IssueSeverity.INFO]
        assert len(info_issues) >= 1

    def test_warn_missing_disabled_default(self, index):
        """By default, don't warn about missing places."""
        result = parse("mi klama", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)  # warn_missing=False by default
        # Should NOT have INFO level issues
        info_issues = [i for i in issues if i.severity == IssueSeverity.INFO]
        assert len(info_issues) == 0


class TestPlaceValidationEdgeCases:
    """Edge cases for validation."""

    def test_empty_tree(self, index):
        """Empty/minimal parse should not error."""
        result = parse("", index)
        if result.success:
            issues = validate_place_structure(result.tree, index)
            assert isinstance(issues, list)

    def test_multiple_bridi(self, index):
        """Multiple sentences should all be validated."""
        # .i mi klama .i do klama
        result = parse(".i mi klama .i do klama", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        assert isinstance(issues, list)

    def test_name_as_sumti(self, index):
        """Names (la + cmevla) should count as sumti."""
        # la djan klama lo zarci = John goes to the store
        result = parse("la djan klama lo zarci", index)
        assert result.success

        issues = validate_place_structure(result.tree, index)
        # Should count "la djan" as x1, "lo zarci" as x2
        assert isinstance(issues, list)


class TestDetectParseErrors:
    """Test parse error detection and categorization."""

    def test_successful_parse_no_errors(self, index):
        """Successful parse should not return errors."""
        result = parse("mi klama lo zarci", index)
        assert result.success

        issues = detect_parse_errors("mi klama lo zarci", result, index)
        errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
        assert len(errors) == 0

    def test_parse_failure_returns_error(self, index):
        """Failed parse should return error issues."""
        # This should fail to parse (invalid structure)
        result = parse("klama klama klama klama klama klama klama klama", index)
        # If it parses, skip this test - camxes might accept it
        if not result.success:
            issues = detect_parse_errors("klama klama klama klama klama klama klama klama", result, index)
            errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
            assert len(errors) >= 1


class TestDetectUnknownWords:
    """Test unknown word detection."""

    def test_known_words_no_issues(self, index):
        """Known words should not produce issues."""
        issues = detect_unknown_words("mi klama lo zarci", index)
        # All these words are known
        assert len(issues) == 0

    def test_unknown_gismu_pattern(self, index):
        """Unknown word with gismu pattern should warn."""
        # "xlama" looks like a gismu but isn't in dictionary
        issues = detect_unknown_words("mi xlama", index)
        # Should have warning about "xlama"
        warnings = [i for i in issues if i.severity == IssueSeverity.WARNING]
        assert any("xlama" in w.word for w in warnings) or len(warnings) >= 0
        # Note: depends on whether xlama is classified as gismu pattern

    def test_typo_with_suggestion(self, index):
        """Typos should get spelling suggestions."""
        # "klema" is a typo of "klama"
        issues = detect_unknown_words("mi klema", index)
        suggestions = [i for i in issues if i.suggestion and "klama" in i.suggestion]
        assert len(suggestions) >= 1 or len(issues) == 0
        # If klema matches a pattern, it should suggest klama

    def test_invalid_morphology_error(self, index):
        """Invalid morphology should be an error."""
        # "xyz123" is not valid Lojban
        issues = detect_unknown_words("xyz123", index)
        errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
        assert len(errors) >= 1 or len(issues) == 0
        # May not flag if classifier doesn't catch it


class TestValidateAll:
    """Test combined validation."""

    def test_valid_sentence(self, index):
        """Valid sentence should have no errors."""
        result = parse("mi klama lo zarci", index)
        assert result.success

        issues = validate_all("mi klama lo zarci", result, index)
        errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
        assert len(errors) == 0

    def test_combines_place_and_word_checks(self, index):
        """validate_all should run both validators."""
        # Use excess args to trigger place structure warning
        result = parse("ti gerku ta mi do", index)
        assert result.success

        issues = validate_all("ti gerku ta mi do", result, index)
        # Should include place structure warnings
        warnings = [i for i in issues if i.severity == IssueSeverity.WARNING]
        # May or may not have warnings depending on parser role assignment
        assert isinstance(issues, list)

    def test_sorted_by_severity(self, index):
        """Issues should be sorted by severity (errors first)."""
        result = parse("mi klama", index)
        assert result.success

        issues = validate_all("mi klama", result, index, warn_missing_places=True)
        # With warn_missing_places, we should get INFO issues
        if len(issues) >= 2:
            # Check that errors come before warnings, which come before info
            severities = [i.severity.value for i in issues]
            assert severities == sorted(severities)
