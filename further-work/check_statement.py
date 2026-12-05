"""Check the four published synthetic balances. Run: python check_statement.py fictional-statement.csv"""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def check(path):
    quantities = (2, 3, 7, 1)
    quotes = tuple(map(Decimal, ("0.01", "5.00", "4.99", "0.01")))
    cash, units = Decimal("1000.00"), 0
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(quotes):
        raise ValueError("Expected four unique settlement decisions")
    for index, (row, quantity, quote) in enumerate(zip(rows, quantities, quotes), start=1):
        unit_price = (quote * Decimal("1.001")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        decision = "refused at unit ceiling"
        if units + quantity <= 12:
            units += quantity
            cash -= quantity * unit_price + Decimal("0.25")
            decision = "filled"
        expected = {"quote_time":str(index),"requested_units":str(quantity),"quote_usd":str(quote),
                    "decision":decision,"closing_cash_usd":str(cash),"closing_units":str(units)}
        if row != expected:
            fields = ", ".join(key for key in expected if row.get(key) != expected[key])
            raise ValueError(f"Quote {index} differs in {fields or 'unexpected fields'}")
    return f"Four quotes reconcile to ${cash} and {units} units."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("statement",type=Path)
    try:
        print(check(parser.parse_args().statement))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
