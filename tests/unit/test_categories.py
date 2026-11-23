"""Tests des catégories (liste unique pour tous les budgets, renommage, fusion)."""

from src.logic.categories import (
    ALL_SCOPES,
    NO_GROUP,
    PRO_SCOPES,
    diff_list,
    list_rows,
    missing_rows,
    new_category_rows,
    ordered_names,
    plan_category_rows,
    scopes_for,
    validate_rename,
)


def _cat(id_, scope, name, direction="expense", group=None):
    return {"id": id_, "business_id": scope, "name": name, "direction": direction, "group_name": group}


CURRENT = [
    _cat("1", "personal", "Courses", group="Alimentation"),
    _cat("2", "household", "Courses", group="Alimentation"),
    _cat("3", "personal", "Médical"),
    _cat("4", "personal", "Salaire", direction="income"),
]


class TestValidateRename:
    def test_ok(self):
        assert validate_rename("Médical", "Santé") is None

    def test_empty(self):
        assert validate_rename("Médical", "  ") is not None

    def test_same(self):
        assert validate_rename("Médical", "Médical") is not None

    def test_protected_cannot_be_renamed_or_merged_away(self):
        for name in ("Épargne", "BNC", "BIC", "ND", "Évenement Privé", "Frais Stripe",
                     "Loyer & prêt", "Participation Charlotte", "Bruno (perso & épargne)",
                     "Salaire Bruno", "Remboursement"):
            assert validate_rename(name, "Autre") is not None

    def test_can_merge_into_protected(self):
        """« Epargne » (sans accent) peut être fusionnée dans « Épargne »."""
        assert validate_rename("Epargne", "Épargne") is None



class TestPlanCategoryRows:
    def test_rename_when_new_does_not_exist(self):
        rows = [{"id": "a", "business_id": "personal", "direction": "expense"}]
        assert plan_category_rows(rows, set()) == (["a"], [])

    def test_merge_when_new_already_exists_for_same_scope_and_direction(self):
        rows = [
            {"id": "a", "business_id": "personal", "direction": "expense"},
            {"id": "b", "business_id": "household", "direction": "expense"},
        ]
        assert plan_category_rows(rows, {("personal", "expense")}) == (["b"], ["a"])

    def test_direction_matters(self):
        rows = [{"id": "a", "business_id": "personal", "direction": "income"}]
        assert plan_category_rows(rows, {("personal", "expense")}) == (["a"], [])


class TestScopes:
    def test_everything_everywhere_except_pro_income(self):
        assert scopes_for("Courses") == ALL_SCOPES
        assert scopes_for("Salaire Bruno") == ALL_SCOPES
        assert scopes_for("BNC") == PRO_SCOPES

    def test_new_category_is_created_in_every_budget(self):
        rows = new_category_rows("Cadeaux", "expense", "Loisirs")
        assert [r["business_id"] for r in rows] == list(ALL_SCOPES)
        assert all(r["group_name"] == "Loisirs" for r in rows)

    def test_missing_rows_fill_the_gaps_with_the_group(self):
        missing = missing_rows(CURRENT)
        courses = [r for r in missing if r["name"] == "Courses"]
        assert {r["business_id"] for r in courses} == {"phi_rising", "booth_in_lyon"}
        assert all(r["group_name"] == "Alimentation" for r in courses)
        assert len(missing) == 2 + 3 + 3   # Courses, Médical, Salaire

    def test_pro_income_stays_where_it_is(self):
        """BNC (Phi Rising) et Évenement Privé (Booth) ne sont pas recopiés dans l'autre activité."""
        assert missing_rows([
            _cat("9", "phi_rising", "BNC", direction="income"),
            _cat("8", "booth_in_lyon", "Évenement Privé", direction="income"),
        ]) == []


class TestOrderedNames:
    def test_expenses_by_group_then_income(self):
        cats = [
            _cat("1", "personal", "Courses", group="Alimentation"),
            _cat("2", "household", "Courses", group="Alimentation"),
            _cat("3", "personal", "Loyer & prêt", group="Logement"),
            _cat("4", "personal", "Aides & CAF", direction="income", group="Revenus"),
            _cat("5", "personal", "Animaux", group="Vie courante"),
            _cat("6", "personal", "Sans rangement"),
        ]
        assert ordered_names(cats) == [
            "Loyer & prêt", "Courses", "Animaux", "Sans rangement", "Aides & CAF",
        ]

    def test_direction_filter(self):
        assert ordered_names(CURRENT, "income") == ["Salaire"]


class TestList:
    def test_one_row_per_name_sorted_by_group(self):
        rows = list_rows(CURRENT, "expense")
        assert [r["name"] for r in rows] == ["Courses", "Médical"]
        assert rows[0]["group"] == "Alimentation"
        assert rows[1]["group"] == NO_GROUP

    def test_pro_only_flag(self):
        rows = list_rows([_cat("9", "phi_rising", "BNC", direction="income")], "income")
        assert rows[0]["pro_only"] is True

    def test_no_change_gives_empty_diff(self):
        edited = [{**r, "delete": False} for r in list_rows(CURRENT, "expense")]
        assert diff_list(CURRENT, edited, "expense") == ({}, [], [])

    def test_group_change(self):
        edited = [{**r, "delete": False} for r in list_rows(CURRENT, "expense")]
        next(r for r in edited if r["name"] == "Médical")["group"] = "Santé"
        assert diff_list(CURRENT, edited, "expense")[0] == {"Médical": "Santé"}

    def test_delete_removes_every_budget(self):
        edited = [{**r, "delete": r["name"] == "Courses"} for r in list_rows(CURRENT, "expense")]
        _, to_delete, errors = diff_list(CURRENT, edited, "expense")
        assert sorted(to_delete) == ["1", "2"] and errors == []

    def test_protected_cannot_be_deleted(self):
        current = [_cat("7", "personal", "Épargne", group="Épargne")]
        edited = [{"name": "Épargne", "group": "Épargne", "delete": True}]
        _, to_delete, errors = diff_list(current, edited, "expense")
        assert to_delete == [] and len(errors) == 1
