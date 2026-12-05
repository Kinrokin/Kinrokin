"""Compare real local handoffs using a checked-out copy of Kintsugi JARVIS."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch


def observe(checkout):
    sys.path.insert(0, str(checkout.resolve() / "tools"))
    import household_handoff as demo

    baseline = {}
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        clock = demo.FakeClock()
        authentication = demo.FixtureIdentityVerifier(clock)
        def identity(name, role, permissions, sources=frozenset()):
            return authentication.issue(demo.Identity(name, role, "demo_queue", frozenset(permissions), sources))
        producer = identity("spark-demo", "producer", ["candidate:submit", "candidate:status"],
                            frozenset({("gmail", "demo_mail")}))
        consumer = identity("pi-demo", "consumer", ["delivery:lease", "delivery:ack", "delivery:history"])
        gateway = demo.Gateway(root / "normal-queue.sqlite", authentication, clock)
        inbox = demo.LocalInbox(root / "normal-inbox.sqlite", gateway.gateway_id, "demo_queue",
                                "pi-demo", {("spark-demo", "gmail", "demo_mail"): "fictional-mail"}, clock=clock)
        submission = gateway.submit_candidate(producer, demo.canonical(demo.example_candidate()))
        tick = demo.ConsumerWorker(gateway, inbox, consumer, clock).tick()
        counts = inbox.summary()
        baseline = {"newly_staged":tick["staged"], "acknowledged":tick["acknowledged"],
                    "local_receipts":counts["receipts"], "errors":tick["errors"],
                    "transport":gateway.get_submission_status(producer, submission["submission_id"])["status"]}
        expected = {"newly_staged":1, "acknowledged":1, "local_receipts":1, "errors":[], "transport":"locally_received"}
        if baseline != expected:
            raise RuntimeError(f"Ordinary delivery differed: {baseline!r}")
        phases = ["before_local_commit", "after_local_commit"]
        observations = [demo.trace(root / phase, phase) for phase in phases]
        normal_tick = demo.ConsumerWorker.tick
        def suppress(worker, *, fault=None):
            return normal_tick(worker, fault=None)
        suppressed = {}
        with patch.object(demo.ConsumerWorker, "tick", suppress):
            for phase in phases:
                try:
                    demo.trace(root / ("suppressed-" + phase), phase)
                except RuntimeError as error:
                    if not str(error).startswith("interruption reached:"):
                        raise
                    suppressed[phase] = str(error)
                else:
                    raise RuntimeError(f"The suppressed fault was accepted: {phase}")
    return {"ordinary_delivery":baseline,"interruptions":observations,"suppressed_fault_checks":suppressed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Path to the reviewed JARVIS checkout")
    print(json.dumps(observe(parser.parse_args().checkout), indent=2))
