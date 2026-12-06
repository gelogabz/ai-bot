"""Turn a question plus retrieved passages into a grounded answer."""

from prompts import SYSTEM_PROMPT, build_user_prompt


def build_messages(question, passages):
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, passages)},
    ]


def answer(client, model, question, passages, temperature=0.2):
    """Call the model once with the retrieved context and return its text."""
    response = client.chat.completions.create(
        model=model,
        messages=build_messages(question, passages),
        temperature=temperature,
    )
    return response.choices[0].message.content.strip()


def stream_answer(client, model, question, passages, temperature=0.2):
    """Yield the answer in chunks as the model produces them."""
    stream = client.chat.completions.create(
        model=model,
        messages=build_messages(question, passages),
        temperature=temperature,
        stream=True,
    )
    for chunk in stream:
        choices = getattr(chunk, "choices", None)
        if not choices:
            continue
        delta = getattr(choices[0], "delta", None)
        text = getattr(delta, "content", None) if delta else None
        if text:
            yield text
