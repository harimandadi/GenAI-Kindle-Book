import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
import ch13_01_tree_index as tree
import ch13_02_tree_search as walk
import ch13_03_structured as table
import ch13_04_knowledge_router as router

class Scripted:
    def __init__(self, *replies):
        self.replies = list(replies)
    def with_structured_output(self, shape):
        return RunnableLambda(lambda _: shape(**self.replies.pop(0)))
    def invoke(self, prompt):
        return AIMessage(self.replies.pop(0))

def test_tree_follows_headings():
    car, home = tree.build_forest()
    repayment = home.children[3]
    assert repayment.title == "Repayment"
    assert [c.title for c in repayment.children] == [
        "Late payment", "Prepayment"]

def test_search_walks_down_and_ignores_bad_ids():
    model = Scripted({"ids": ["car_loan", "nope"]},
                     {"ids": ["car_loan.3"]},
                     {"ids": ["car_loan.4"]})
    nodes, path = walk.search("late fee", model=model)
    assert path == ["car_loan", "car_loan.3", "car_loan.4"]
    assert "3 percent" in nodes[0].text

@pytest.mark.parametrize("product, expected", [
    ("car", "3 percent"), ("home' OR '1'='1", "No such fee.")])
def test_fee_lookup_is_safe(product, expected):
    out = table.lookup_fee(table.load_fees(), product, "late_emi")
    assert expected in out

def test_fee_question_uses_the_table():
    model = Scripted(
        {"kind": "fee", "product": "home", "fee": "processing"})
    assert "0.50 percent" in router.answer("fee?", model)

def test_no_section_means_no_answer():
    model = Scripted(
        {"kind": "policy", "product": "home", "fee": "none"},
        {"ids": []})
    assert router.answer("gold rate?", model).startswith("I could")

def test_keyword_fallback_when_tree_finds_nothing():
    model = Scripted(
        {"kind": "policy", "product": "car", "fee": "none"},
        {"ids": []}, "3 percent (car_loan.4)")
    assert "car_loan.4" in router.answer("late payment?", model)
    found = walk.keyword_search(
        "late payment", tree.build_forest(), "car")
    assert found[0].id == "car_loan.4"
