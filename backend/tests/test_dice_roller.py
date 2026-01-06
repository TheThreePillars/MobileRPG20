"""
Unit Tests for Dice Rolling Service

Tests the DiceRoller class and all its functionality.
"""

import pytest
from app.services.game.dice import DiceRoller, DiceResult, quick_roll


class TestDiceNotationParsing:
    """Test dice notation parsing."""

    def test_simple_dice(self):
        """Test parsing simple dice notation."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("1d20")
        assert count == 1
        assert sides == 20
        assert modifier == 0
        assert kh is None
        assert kl is None

    def test_dice_with_positive_modifier(self):
        """Test parsing dice with positive modifier."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("2d6+3")
        assert count == 2
        assert sides == 6
        assert modifier == 3

    def test_dice_with_negative_modifier(self):
        """Test parsing dice with negative modifier."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("1d8-2")
        assert count == 1
        assert sides == 8
        assert modifier == -2

    def test_keep_highest(self):
        """Test parsing keep highest notation."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("4d6kh3")
        assert count == 4
        assert sides == 6
        assert modifier == 0
        assert kh == 3
        assert kl is None

    def test_keep_lowest(self):
        """Test parsing keep lowest notation."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("4d6kl1")
        assert count == 4
        assert sides == 6
        assert kl == 1
        assert kh is None

    def test_keep_highest_with_modifier(self):
        """Test parsing keep highest with modifier."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("3d6kh2+4")
        assert count == 3
        assert sides == 6
        assert modifier == 4
        assert kh == 2

    def test_case_insensitive(self):
        """Test that notation is case-insensitive."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation("1D20+5")
        assert count == 1
        assert sides == 20
        assert modifier == 5

    def test_whitespace_handling(self):
        """Test that whitespace is handled correctly."""
        roller = DiceRoller()

        count, sides, modifier, kh, kl = roller.parse_dice_notation(" 1d20 + 5 ")
        assert count == 1
        assert sides == 20
        assert modifier == 5

    def test_invalid_notation(self):
        """Test that invalid notation raises ValueError."""
        roller = DiceRoller()

        with pytest.raises(ValueError):
            roller.parse_dice_notation("invalid")

        with pytest.raises(ValueError):
            roller.parse_dice_notation("d20")

        with pytest.raises(ValueError):
            roller.parse_dice_notation("1d")

    def test_invalid_ranges(self):
        """Test that invalid ranges raise ValueError."""
        roller = DiceRoller()

        with pytest.raises(ValueError):
            roller.parse_dice_notation("0d20")  # Count too low

        with pytest.raises(ValueError):
            roller.parse_dice_notation("101d20")  # Count too high

        with pytest.raises(ValueError):
            roller.parse_dice_notation("1d1")  # Sides too low

        with pytest.raises(ValueError):
            roller.parse_dice_notation("1d1001")  # Sides too high


class TestBasicRolling:
    """Test basic dice rolling functionality."""

    def test_roll_returns_dice_result(self):
        """Test that roll returns a DiceResult object."""
        roller = DiceRoller()
        result = roller.roll("1d20")

        assert isinstance(result, DiceResult)
        assert result.dice == "1d20"
        assert len(result.rolls) == 1
        assert 1 <= result.rolls[0] <= 20
        assert result.modifier == 0
        assert result.total == result.rolls[0]

    def test_roll_with_modifier(self):
        """Test rolling with a modifier."""
        roller = DiceRoller()
        result = roller.roll("1d20+5")

        assert result.modifier == 5
        assert result.total == result.rolls[0] + 5

    def test_multiple_dice(self):
        """Test rolling multiple dice."""
        roller = DiceRoller()
        result = roller.roll("3d6")

        assert len(result.rolls) == 3
        assert all(1 <= r <= 6 for r in result.rolls)
        assert result.total == sum(result.rolls)

    def test_roll_range(self):
        """Test that rolls are within valid range."""
        roller = DiceRoller()

        # Roll many times to ensure range is correct
        for _ in range(100):
            result = roller.roll("1d20")
            assert 1 <= result.total <= 20

            result = roller.roll("2d6")
            assert 2 <= result.total <= 12


class TestCriticalDetection:
    """Test critical success and failure detection."""

    def test_critical_success_not_on_non_d20(self):
        """Test that critical success only applies to d20."""
        roller = DiceRoller()

        # Even if we somehow roll max, it shouldn't be critical
        result = roller.roll("1d6")
        assert not result.is_critical_success

    def test_critical_failure_not_on_non_d20(self):
        """Test that critical failure only applies to d20."""
        roller = DiceRoller()

        result = roller.roll("1d6")
        assert not result.is_critical_failure

    def test_no_critical_on_keep_highest(self):
        """Test that keep highest doesn't trigger criticals."""
        roller = DiceRoller()

        result = roller.roll("4d20kh1")
        # Even if one die is 20, it's not a "natural 20" for criticals
        assert not result.is_critical_success


class TestKeepHighestLowest:
    """Test keep highest/lowest functionality."""

    def test_keep_highest_basics(self):
        """Test basic keep highest functionality."""
        roller = DiceRoller()
        result = roller.roll("4d6kh3")

        assert len(result.rolls) == 4
        assert len(result.kept_rolls) == 3
        assert len(result.dropped_rolls) == 1

        # Kept rolls should be the three highest
        assert result.kept_rolls == sorted(result.rolls, reverse=True)[:3]
        assert result.total == sum(result.kept_rolls) + result.modifier

    def test_keep_lowest_basics(self):
        """Test basic keep lowest functionality."""
        roller = DiceRoller()
        result = roller.roll("4d6kl2")

        assert len(result.rolls) == 4
        assert len(result.kept_rolls) == 2
        assert len(result.dropped_rolls) == 2

        # Kept rolls should be the two lowest
        assert result.kept_rolls == sorted(result.rolls)[:2]
        assert result.total == sum(result.kept_rolls) + result.modifier


class TestAttackRolls:
    """Test attack roll functionality."""

    def test_attack_roll_structure(self):
        """Test that attack roll returns correct structure."""
        roller = DiceRoller()
        result = roller.roll_attack(
            bab=5,
            ability_modifier=3,
            target_ac=15
        )

        assert 'attack_roll' in result
        assert 'hit' in result
        assert 'critical_threat' in result
        assert isinstance(result['attack_roll'], DiceResult)
        assert isinstance(result['hit'], bool)

    def test_attack_hit_calculation(self):
        """Test that hit is calculated correctly."""
        roller = DiceRoller()

        # Force a hit scenario (modifier so high it always hits)
        result = roller.roll_attack(
            bab=100,
            ability_modifier=0,
            target_ac=15
        )
        assert result['hit'] is True

        # Force a miss scenario
        result = roller.roll_attack(
            bab=0,
            ability_modifier=0,
            target_ac=100
        )
        assert result['hit'] is False

    def test_attack_with_damage(self):
        """Test attack with damage roll."""
        roller = DiceRoller()
        result = roller.roll_attack(
            bab=5,
            ability_modifier=3,
            target_ac=15,
            damage_dice="1d8",
            damage_bonus=3
        )

        if result['hit']:
            assert result['damage_roll'] is not None
            assert result['total_damage'] is not None
            assert isinstance(result['damage_roll'], DiceResult)
        else:
            assert result['damage_roll'] is None
            assert result['total_damage'] is None


class TestSkillChecks:
    """Test skill check functionality."""

    def test_skill_check_structure(self):
        """Test that skill check returns correct structure."""
        roller = DiceRoller()
        result = roller.roll_skill_check(
            skill_modifier=7,
            dc=15,
            skill_name="Perception"
        )

        assert 'roll' in result
        assert 'success' in result
        assert 'margin' in result
        assert 'skill_name' in result
        assert 'dc' in result

    def test_skill_check_success_calculation(self):
        """Test that success is calculated correctly."""
        roller = DiceRoller()

        # Very high modifier should always succeed
        result = roller.roll_skill_check(skill_modifier=100, dc=10)
        assert result['success'] is True

        # Very high DC should always fail
        result = roller.roll_skill_check(skill_modifier=0, dc=100)
        assert result['success'] is False

    def test_skill_check_margin(self):
        """Test that margin is calculated correctly."""
        roller = DiceRoller()
        result = roller.roll_skill_check(skill_modifier=5, dc=15)

        expected_margin = result['roll'].total - 15
        assert result['margin'] == expected_margin


class TestSavingThrows:
    """Test saving throw functionality."""

    def test_saving_throw_structure(self):
        """Test that saving throw returns correct structure."""
        roller = DiceRoller()
        result = roller.roll_saving_throw(
            save_bonus=5,
            dc=14,
            save_type="Fortitude"
        )

        assert 'roll' in result
        assert 'success' in result
        assert 'margin' in result
        assert 'save_type' in result
        assert 'dc' in result


class TestInitiative:
    """Test initiative rolling."""

    def test_initiative_structure(self):
        """Test that initiative returns correct structure."""
        roller = DiceRoller()
        result = roller.roll_initiative(dex_modifier=3)

        assert 'roll' in result
        assert 'initiative' in result
        assert isinstance(result['roll'], DiceResult)
        assert isinstance(result['initiative'], int)

    def test_initiative_calculation(self):
        """Test that initiative is calculated correctly."""
        roller = DiceRoller()
        result = roller.roll_initiative(dex_modifier=3)

        # Initiative should be d20 + modifier
        expected = result['roll'].total
        assert result['initiative'] == expected


class TestDamageRolls:
    """Test damage rolling."""

    def test_damage_roll_structure(self):
        """Test that damage roll returns correct structure."""
        roller = DiceRoller()
        result = roller.roll_damage("1d8", bonus=3)

        assert 'roll' in result
        assert 'total_damage' in result
        assert isinstance(result['roll'], DiceResult)

    def test_damage_calculation(self):
        """Test that damage is calculated correctly."""
        roller = DiceRoller()
        result = roller.roll_damage("2d6", bonus=4)

        assert result['total_damage'] == sum(result['roll'].rolls) + 4


class TestMultipleRolls:
    """Test rolling multiple dice at once."""

    def test_roll_multiple(self):
        """Test rolling multiple notations."""
        roller = DiceRoller()
        results = roller.roll_multiple(["1d20+5", "2d6+3", "1d4"])

        assert len(results) == 3
        assert all(isinstance(r, DiceResult) for r in results)
        assert results[0].dice == "1d20+5"
        assert results[1].dice == "2d6+3"
        assert results[2].dice == "1d4"


class TestAbilityScoreRolling:
    """Test ability score rolling for character creation."""

    def test_ability_scores_structure(self):
        """Test that ability scores returns correct structure."""
        roller = DiceRoller()
        scores = roller.roll_ability_scores()

        assert len(scores) == 6
        assert 'str' in scores
        assert 'dex' in scores
        assert 'con' in scores
        assert 'int' in scores
        assert 'wis' in scores
        assert 'cha' in scores

    def test_ability_scores_method_4d6kh3(self):
        """Test 4d6 keep highest 3 method."""
        roller = DiceRoller()
        scores = roller.roll_ability_scores(method="4d6kh3")

        # Scores should be between 3 and 18
        assert all(3 <= score <= 18 for score in scores.values())

    def test_ability_scores_method_3d6(self):
        """Test standard 3d6 method."""
        roller = DiceRoller()
        scores = roller.roll_ability_scores(method="3d6")

        # Scores should be between 3 and 18
        assert all(3 <= score <= 18 for score in scores.values())


class TestQuickRoll:
    """Test quick roll function."""

    def test_quick_roll_works(self):
        """Test that quick_roll works without database."""
        result = quick_roll("1d20+5")

        assert isinstance(result, DiceResult)
        assert result.dice == "1d20+5"


class TestDiceResultString:
    """Test DiceResult string representation."""

    def test_string_representation(self):
        """Test that DiceResult converts to string nicely."""
        result = DiceResult(
            dice="1d20+5",
            rolls=[15],
            modifier=5,
            total=20
        )

        str_result = str(result)
        assert "1d20+5" in str_result
        assert "15" in str_result
        assert "20" in str_result
