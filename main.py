"""Bayan — a grounded assistant for bettergov.ph.

    python main.py "How do I renew my Philippine passport?"
    python main.py "requirements for an NBI clearance" --k 8
    python main.py "SSS sickness benefit" --provider ollama
    python main.py "how to get a TIN" --offline      # retrieval only, no model

Retrieval runs over a local snapshot of the site; the answer is generated only
from the passages found, with citations.
"""

import argparse
import sys
import textwrap

from dotenv import load_dotenv

import assistant
from corpus import load_documents
from providers import PROVIDERS, ProviderError, ensure_ready, make_client
from retrieval import BM25Index

RULE = "\u2500" * 68


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="bayan",
        description="Ask a question about bettergov.ph and get a grounded answer.",
    )
    parser.add_argument("question", nargs="*", help="what you want to know")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="openrouter")
    parser.add_argument("--model", help="override the provider's default model")
    parser.add_argument("-k", "--context", type=int, default=6, help="passages to retrieve (default: 6)")
    parser.add_argument("--offline", action="store_true", help="show retrieved passages without calling a model")
    parser.add_argument("--show-prompt", action="store_true", help="print the grounded prompt sent to the model")
    return parser.parse_args(argv)


def _wrap(text, indent="  "):
    return "\n".join(textwrap.fill(line, width=78, initial_indent=indent, subsequent_indent=indent)
                     for line in text.splitlines() or [""])


def _print_sources(passages, scores=None):
    print("  Sources")
    for number, passage in enumerate(passages, start=1):
        score = f"  ({scores[number - 1]:.2f})" if scores else ""
        print(f"    [{number}] {passage.title}{score}")
        print(textwrap.fill(passage.url, width=76, initial_indent="        ", subsequent_indent="        "))
        preview = " ".join(passage.text.split())[:200]
        if preview:
            print(textwrap.fill(preview, width=76, initial_indent="        ", subsequent_indent="        "))
    print()


def run(args):
    question = " ".join(args.question).strip()
    if not question:
        raise SystemExit("bayan: ask a question, e.g.  python main.py \"how do I get a passport?\"")

    documents = load_documents()
    index = BM25Index(documents)
    results = index.search(question, k=args.context)
    if not results:
        print("No matching services or guides were found in the snapshot.")
        return 0

    passages = [document for document, _ in results]
    scores = [score for _, score in results]

    print(RULE)
    print("  BAYAN \u00b7 assistant for bettergov.ph")
    print(RULE)
    print(f"  question   {question}")
    print(f"  retrieved  {len(passages)} of {len(documents)} documents")
    print()

    if args.offline:
        _print_sources(passages, scores)
        print("  --offline: retrieval only. Drop the flag to generate an answer.")
        return 0

    provider = PROVIDERS[args.provider]
    model = args.model or provider.default_model
    client = make_client(provider)
    status = ensure_ready(provider, client, model)

    if args.show_prompt:
        print("  --- prompt sent to the model ---")
        for message in assistant.build_messages(question, passages):
            print(_wrap(f"{message['role'].upper()}: {message['content']}"))
        print()

    reply = assistant.answer(client, model, question, passages)

    print(f"  provider   {provider.name} \u00b7 {model}  [{status}]")
    print()
    print("  Answer")
    print(_wrap(reply))
    print()
    _print_sources(passages, scores)
    print("  Confirm details on the official website before acting \u2014 requirements change.")
    return 0


def main(argv=None):
    load_dotenv()
    try:
        return run(parse_args(argv))
    except ProviderError as error:
        print(f"\n{error}\n", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
