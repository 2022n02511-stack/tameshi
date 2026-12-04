import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted, rejected = [], []
    seen_ids, refunded = set(), set()
    originals = {}

    def valid_amount(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 and math.isfinite(v)

    for t in transactions:
        tid = t.get("id")
        if not isinstance(tid, str) or not tid or tid in seen_ids:
            rejected.append(tid)
            continue
        seen_ids.add(tid)
        typ = t.get("type")
        if typ == "deposit":
            acct = t.get("account")
            amt = t.get("amount")
            if acct not in balances or not valid_amount(amt):
                rejected.append(tid); continue
            balances[acct] += amt
            accepted.append(tid); originals[tid] = t
        elif typ == "withdraw":
            acct = t.get("account")
            amt = t.get("amount")
            if acct not in balances or not valid_amount(amt) or balances[acct] < amt:
                rejected.append(tid); continue
            balances[acct] -= amt
            accepted.append(tid); originals[tid] = t
        elif typ == "transfer":
            src = t.get("from_account")
            dst = t.get("to_account")
            amt = t.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt) or balances[src] < amt:
                rejected.append(tid); continue
            balances[src] -= amt; balances[dst] += amt
            accepted.append(tid); originals[tid] = t
        elif typ == "refund":
            oid = t.get("original_transaction_id")
            if not oid or oid not in originals or oid in refunded:
                rejected.append(tid); continue
            orig = originals[oid]
            otyp = orig.get("type")
            oamt = orig.get("amount")
            if otyp == "deposit":
                acct = orig.get("account")
                if balances[acct] < oamt:
                    rejected.append(tid); continue
                balances[acct] -= oamt
            elif otyp == "withdraw":
                acct = orig.get("account")
                balances[acct] += oamt
            elif otyp == "transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                if balances[dst] < oamt:
                    rejected.append(tid); continue
                balances[src] += oamt; balances[dst] -= oamt
            else:
                rejected.append(tid); continue
            accepted.append(tid); refunded.add(oid)
        else:
            rejected.append(tid)
    return {"balances": balances, "accepted": accepted, "rejected": rejected}
