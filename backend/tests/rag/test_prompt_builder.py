"""Unit tests for PromptBuilder component."""

from app.rag.prompt_builder import PromptBuilder


def test_prompt_builder_structure():
    builder = PromptBuilder()
    query = "What is the return policy?"
    context = "[Source: policy.pdf | Page: 2]\nItems can be returned within 30 days."

    system_prompt, user_prompt = builder.build_prompts(query=query, context=context)

    # 1. System instruction checks
    assert "DocuMind AI" in system_prompt
    assert "Grounded Answering" in system_prompt
    assert "Insufficient Evidence" in system_prompt
    assert "Untrusted Material" in system_prompt or "Anti-Instruction" in system_prompt

    # 2. User prompt separation and bounding checks
    assert "--- BEGIN DOCUMENT CONTEXT ---" in user_prompt
    assert "--- END DOCUMENT CONTEXT ---" in user_prompt
    assert "[Source: policy.pdf | Page: 2]" in user_prompt
    assert "Items can be returned within 30 days." in user_prompt
    assert "USER QUESTION:\nWhat is the return policy?" in user_prompt


def test_prompt_builder_strips_whitespace():
    builder = PromptBuilder()
    query = "   How to reset password?   "
    context = "   Password reset is under settings.   "

    _, user_prompt = builder.build_prompts(query=query, context=context)

    assert "USER QUESTION:\nHow to reset password?" in user_prompt
    assert "--- BEGIN DOCUMENT CONTEXT ---\nPassword reset is under settings.\n--- END DOCUMENT CONTEXT ---" in user_prompt
