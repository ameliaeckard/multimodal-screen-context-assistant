import pytest
from src.interaction_flow import (is_affirmative, is_negative,
    is_edit_offer_warranted, offer_is_live, with_edit_offer)


@pytest.mark.parametrize("phrase", ["yes", "Yes, please!", "yeah", "go ahead",
                                     "apply the changes", "please do", "I approve"])
def test_explicit_affirmative(phrase):
    assert is_affirmative(phrase)


@pytest.mark.parametrize("phrase", ["yes, but don't do it", "I said yes yesterday",
                                     "I think this is right", "can you help me"])
def test_not_ambiguous_confirmation(phrase):
    assert not is_affirmative(phrase)


def test_negative_and_offer_expiry():
    assert is_negative("No thanks.")
    assert is_negative("cancel")
    assert not is_negative("I have no idea")
    assert offer_is_live(100, now=160)
    assert not offer_is_live(100, now=221)


def test_edit_offer_requires_explicit_user_context():
    base = {"user_question": "How do I change this addition into multiplication?",
            "status": "no_issue", "fix": ""}
    assert is_edit_offer_warranted(base)
    assert not is_edit_offer_warranted({**base, "user_question": "Post-action verification"})
    assert not is_edit_offer_warranted({**base, "user_question": ""})
    assert is_edit_offer_warranted({**base, "user_question": "What's wrong?",
                                    "status": "issue", "fix": "Change a setting"})
    assert not is_edit_offer_warranted({**base, "user_question": "What is this?",
                                        "status": "no_issue"})


def test_offer_avoids_repeated_question():
    assert with_edit_offer("Change a + b to a * b.").endswith("Would you like me to edit this?")
    original = "You can change it. Would you like me to edit this?"
    assert with_edit_offer(original) == original

def test_follow_up_do_it_for_me_uses_saved_goal():
    report = {"user_question": "Are you able to do it for me?",
              "status": "no_issue", "fix": ""}
    assert is_edit_offer_warranted(report, explicit_goal="Turn addition into multiplication")
    assert not is_edit_offer_warranted(report, explicit_goal="")
