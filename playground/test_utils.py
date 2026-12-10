import pytest

from utils import calculate_average, get_user_name


class TestCalculateAverage:
    def test_integers(self):
        assert calculate_average([1, 2, 3, 4]) == 2.5

    def test_single_value(self):
        assert calculate_average([7]) == 7

    def test_floats(self):
        assert calculate_average([0.1, 0.2, 0.3]) == pytest.approx(0.2)

    def test_negative_numbers(self):
        assert calculate_average([-2, 2, -4, 4]) == 0

    def test_empty_list_returns_zero(self):
        result = calculate_average([])
        assert result == 0.0
        assert isinstance(result, float)

    def test_empty_tuple_returns_zero(self):
        assert calculate_average(()) == 0.0

    def test_generator(self):
        assert calculate_average(x for x in [2, 4, 6]) == 4

    def test_empty_generator(self):
        assert calculate_average(x for x in []) == 0.0

    def test_does_not_mutate_input(self):
        data = [3, 1, 2]
        calculate_average(data)
        assert data == [3, 1, 2]


class TestGetUserName:
    def test_returns_upper_case_name(self):
        assert get_user_name({"name": "alice"}) == "ALICE"

    def test_mixed_case_and_spaces(self):
        assert get_user_name({"name": "Ada Lovelace"}) == "ADA LOVELACE"

    def test_already_upper(self):
        assert get_user_name({"name": "BOB"}) == "BOB"

    def test_empty_name(self):
        assert get_user_name({"name": ""}) == ""

    def test_none_user(self):
        assert get_user_name(None) == ""

    def test_missing_name_key(self):
        assert get_user_name({"email": "a@example.com"}) == ""

    def test_name_is_none(self):
        assert get_user_name({"name": None}) == ""

    @pytest.mark.parametrize("name", [123, ["alice"], {"first": "a"}])
    def test_non_string_name(self, name):
        assert get_user_name({"name": name}) == ""

    @pytest.mark.parametrize("user", ["alice", 42, ["alice"], object()])
    def test_non_dict_user(self, user):
        assert get_user_name(user) == ""
